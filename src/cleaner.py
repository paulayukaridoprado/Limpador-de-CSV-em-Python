from pathlib import Path
import re
import unicodedata
import pandas as pd

ENCODINGS_TO_TRY = ["utf-8", "utf-8-sig", "utf-16", "cp1252", "latin1"]
SEPARATORS_TO_TRY = [";", ",", "\t", "|"]


def detect_encoding(file_path: Path) -> str:
    # Detecta o encoding testando os formatos mais comuns em arquivos CSV
    for enc in ENCODINGS_TO_TRY:
        try:
            with open(file_path, "r", encoding=enc) as f:
                f.read(4096)
            return enc
        except (UnicodeDecodeError, UnicodeError):
            continue
    return "latin1"


def detect_separator(file_path: Path, encoding: str) -> str:
    # Infere o separador olhando a primeira linha não vazia do arquivo
    with open(file_path, "r", encoding=encoding, errors="replace") as f:
        sample = ""
        for _ in range(10):
            line = f.readline()
            if not line:
                break
            if line.strip():
                sample += line
                break

    if not sample:
        return ","

    best_sep = ","
    best_count = 0
    for sep in SEPARATORS_TO_TRY:
        count = sample.count(sep)
        if count > best_count:
            best_count = count
            best_sep = sep
    return best_sep


def to_snake_case(name: str) -> str:
    # Padroniza todas as colunas para snake_case
    name = unicodedata.normalize("NFKD", str(name))
    name = "".join(ch for ch in name if not unicodedata.combining(ch))
    name = name.strip()
    name = re.sub(r"(.)([A-Z][a-z]+)", r"\1_\2", name)
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    name = name.lower()
    name = re.sub(r"[^a-z0-9]+", "_", name)
    return name.strip("_") or "coluna"


def deduplicate_columns(columns: list[str]) -> list[str]:
    # Garante que não existam dois nomes de coluna idênticos
    seen: dict[str, int] = {}
    result: list[str] = []
    for col in columns:
        count = seen.get(col, 0) + 1
        seen[col] = count
        result.append(col if count == 1 else f"{col}_{count}")
    return result


def clean_text_columns(df: pd.DataFrame) -> pd.DataFrame:
    # Remove espaços extras no início e padroniza valores nulos
    df = df.copy()
    null_tokens = {"", "na", "n/a", "null", "none", "nan", "nat"}
    text_cols = df.select_dtypes(include=["object", "string"]).columns

    for col in text_cols:
        series = df[col].astype("string").str.strip()
        series = series.str.replace(r"\s+", " ", regex=True)
        lowered = series.str.lower()
        df[col] = series.mask(lowered.isin(null_tokens), pd.NA)

    return df


def auto_parse_dates(df: pd.DataFrame, min_match_ratio: float = 0.8) -> pd.DataFrame:
    # Converte colunas de texto que parecem datas
    df = df.copy()
    date_hint_pattern = re.compile(r"data|dt|date|prazo|vencimento|criacao|atualizacao", re.I)

    for col in df.select_dtypes(include=["object", "string"]).columns:
        non_null = df[col].dropna()
        if non_null.empty:
            continue

        # Só tenta converter se o nome sugerir data ou se os valores tiverem cara de data/hora
        looks_like_date_col = bool(date_hint_pattern.search(col))
        sample_vals = non_null.head(30).astype(str)
        looks_like_date_val = sample_vals.str.contains(
            r"(\d{1,4}[/-]\d{1,2}[/-]\d{2,4})", regex=True
        ).mean() >= 0.7

        if not (looks_like_date_col or looks_like_date_val):
            continue

        parsed = pd.to_datetime(non_null, errors="coerce", dayfirst=True)
        success_ratio = parsed.notna().mean()
        if success_ratio >= min_match_ratio:
            full_parsed = pd.to_datetime(df[col], errors="coerce", dayfirst=True)
            df[col] = full_parsed

    return df


def _parse_number_token(raw: str) -> float | None:
    # Converte uma string numérica ou monetária (pt-BR ou en-US) para float
    s = raw.strip()
    if not s:
        return None

    # Trata valores negativos entre parênteses
    is_negative = False
    if s.startswith("(") and s.endswith(")"):
        is_negative = True
        s = s[1:-1].strip()

    # Remove símbolos de moeda e espaços em branco
    s = re.sub(r"[R$US$€£¥\s\u00a0]", "", s, flags=re.IGNORECASE)

    if not s:
        return None

    if s.startswith("-"):
        is_negative = True
        s = s[1:]
    elif s.startswith("+"):
        s = s[1:]

    # Garante que restaram apenas dígitos, pontos e vírgulas
    if not re.fullmatch(r"[\d.,]+", s):
        return None

    has_dot = "." in s
    has_comma = "," in s

    if has_dot and has_comma:
        # O último separador indica o decimal o outro é milhar
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif has_comma:
        parts = s.split(",")
        # Se houver apenas uma vírgula e até 2 casas decimais, trata como decimal
        if len(parts) == 2 and len(parts[1]) <= 2:
            s = f"{parts[0].replace('.', '')}.{parts[1]}"
        else:
            s = s.replace(",", "")
    elif has_dot:
        parts = s.split(".")
        # Ex.: "1.500" (milhar com 3 dígitos exatos) vs "1.5" ou "12.3456"
        if len(parts) > 2 or (
            len(parts) == 2
            and len(parts[1]) == 3
            and len(parts[0]) <= 3
            and raw.strip().startswith(("R$", "$", "€", "£"))
        ):
            s = "".join(parts)

    try:
        value = float(s)
        return -value if is_negative else value
    except ValueError:
        return None


def clean_numbers_and_currency(df: pd.DataFrame, min_match_ratio: float = 0.8) -> pd.DataFrame:
    # Converte colunas textuais com valores numéricos para numérico
    df = df.copy()
    money_or_num_hint = re.compile(
        r"valor|preco|preço|custo|receita|despesa|saldo|montante|salario|salário|total|taxa|vlr|amount|price|cost|revenue|balance",
        re.IGNORECASE,
    )
    numeric_pattern = re.compile(
        r"^[\s\u00a0()+-]*(?:R\$|US\$|\$|€|£)?[\s\u00a0]*\d[\d.,\s\u00a0]*\)*$"
    )

    for col in df.select_dtypes(include=["object", "string"]).columns:
        non_null = df[col].dropna().astype(str).str.strip()
        if non_null.empty:
            continue

        has_hint = bool(money_or_num_hint.search(col))
        looks_numeric = non_null.str.match(numeric_pattern).mean() >= 0.7

        if not (has_hint or looks_numeric):
            continue

        parsed = non_null.map(_parse_number_token)
        success_ratio = parsed.notna().mean()

        if success_ratio >= min_match_ratio:
            df[col] = df[col].map(
                lambda x: _parse_number_token(str(x)) if pd.notna(x) else pd.NA
            )
            df[col] = pd.to_numeric(df[col], errors="coerce")

    return df


def clean_csv_file(
    input_path: str | Path,
    output_path: str | Path,
    sep: str | None = None,
    encoding: str | None = None,
    output_sep: str = ";",
    drop_duplicates: bool = True,
    subset_duplicates: list[str] | None = None,
    clean_numbers: bool = True,
    parse_dates: bool = True,
) -> dict:
    # Limpa qualquer arquivo CSV e salva o resultado
    src = Path(input_path)
    dst = Path(output_path)
    dst.parent.mkdir(parents=True, exist_ok=True)

    used_encoding = encoding or detect_encoding(src)
    used_sep = sep or detect_separator(src, used_encoding)

    df = pd.read_csv(src, sep=used_sep, encoding=used_encoding, low_memory=False)
    initial_rows, initial_cols = df.shape

    # Padroniza nomes de colunas sem duplicatas
    normalized_cols = deduplicate_columns([to_snake_case(c) for c in df.columns])
    df.columns = normalized_cols

    # Limpa textos e remover linhas vazias
    df = clean_text_columns(df)
    df = df.dropna(how="all")

    # Limpa números e moedas antes da conversão de datas
    if clean_numbers:
        df = clean_numbers_and_currency(df)

    # Converte datas automaticamente
    if parse_dates:
        df = auto_parse_dates(df)

    # Remove duplicatas
    duplicates_removed = 0
    if drop_duplicates:
        valid_subset = None
        if subset_duplicates:
            valid_subset = [
                to_snake_case(c) for c in subset_duplicates if to_snake_case(c) in df.columns
            ]
        before = len(df)
        df = df.drop_duplicates(subset=valid_subset if valid_subset else None, keep="first")
        duplicates_removed = before - len(df)

    # Exporta CSV limpo
    df.to_csv(dst, index=False, sep=output_sep, encoding="utf-8-sig")

    return {
        "arquivo_entrada": src.name,
        "arquivo_saida": str(dst),
        "encoding_detectado": used_encoding,
        "separador_detectado": repr(used_sep),
        "linhas_iniciais": initial_rows,
        "linhas_finais": len(df),
        "colunas": len(df.columns),
        "duplicatas_removidas": duplicates_removed,
        "nulos_restantes": int(df.isna().sum().sum()),
    }


def clean_folder(
    input_dir: str | Path = "data/raw",
    output_dir: str | Path = "data/processed",
    suffix: str = "_limpo",
) -> list[dict]:
    # Processa todos os arquivos .csv dentro de uma pasta
    src_dir = Path(input_dir)
    dst_dir = Path(output_dir)
    dst_dir.mkdir(parents=True, exist_ok=True)

    summaries: list[dict] = []
    for csv_file in sorted(src_dir.glob("*.csv")):
        out_file = dst_dir / f"{csv_file.stem}{suffix}.csv"
        summaries.append(clean_csv_file(csv_file, out_file))
    return summaries