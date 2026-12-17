from pathlib import Path
from src.cleaner import clean_folder


def main() -> None:
    raw_dir = Path("data/raw")
    processed_dir = Path("data/processed")
    raw_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    csv_files = list(raw_dir.glob("*.csv"))
    print(f"Arquivos .csv encontrados em '{raw_dir}': {[f.name for f in csv_files]}")
   
    #Limpa todos os .csv que estiverem em raw
    summaries = clean_folder(input_dir=raw_dir, output_dir=processed_dir)

    if not summaries:
        print("Nenhum arquivo .csv foi processado.")
        return

    for item in summaries:
        print(f"\n✔ {item['arquivo_entrada']} -> {item['arquivo_saida']}")
        for chave, valor in item.items():
            if chave not in {"arquivo_entrada", "arquivo_saida"}:
                print(f"   - {chave}: {valor}")


if __name__ == "__main__":
    main()