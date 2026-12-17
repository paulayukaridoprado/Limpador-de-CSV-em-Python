# Limpador de CSV com Python

Projeto em Python para higienização e padronização genérica de arquivos CSV, projetado para lidar com diferentes *encodings*, separadores, formatos de texto, valores numéricos/monetários, datas e duplicatas.

## Funcionalidades

* **Detecção automática de *encoding* e separador:** identifica formatos comuns como `utf-8`, `utf-8-sig`, `utf-16`, `cp1252` e `latin1`, além de separadores como `;`, `,`, `\t` e `|`.
* **Padronização de colunas:** converte nomes de colunas para `snake_case` sem acentos e evita colunas duplicadas (`coluna_2`).
* **Limpeza de textos e nulos:** remove espaços extras nas pontas, colapsa múltiplos espaços internos e normaliza tokens vazios/nulos (`""`, `"na"`, `"n/a"`, `"null"`, `"none"`, `"nan"`, `"nat"`).
* **Limpeza de números e moedas:** converte valores numéricos e monetários (como `R$ 1.234,56`, `(1.234,56)` ou `1,234.56`) para tipo numérico.
* **Conversão de datas:** identifica e converte colunas de data de forma segura quando a taxa de correspondência atinge o limiar configurado.
* **Remoção de duplicatas:** descarta linhas completamente vazias e registros duplicados (exatos ou por subconjunto de colunas).
* **Processamento em lote:** varre a pasta `data/raw/` e exporta os arquivos tratados em `data/processed/`.

### MODO DE USO
* **Crie e ative o ambiente virtual** dentro da pasta do projeto: no terminal, rode `python -m venv .venv` e depois `.\.venv\Scripts\Activate.ps1` no Windows ou `source .venv/bin/activate` no Linux/macOS.
* **Instale a biblioteca `pandas`** com `pip install pandas`.
* **Coloque os arquivos `.csv`** que deseja limpar dentro da pasta `data/raw/` (os originais não serão alterados).
* **Execute `python run.py`** no terminal.
* **Confira o resultado:** ao final, o programa mostrará um resumo no terminal e salvará as versões limpas e prontas para uso na pasta `data/processed/` com o sufixo `_limpo.csv`.
