# Evidências da avaliação de testabilidade da Astronomy App

Suplemento do TCC **Avaliação da testabilidade de uma aplicação de automação astronômica em Python**. Versão definitiva v1.0.0.

O estudo usa o commit [5ece9759f6aa49c7228d7564c0b7a38e94ceb55f](https://github.com/edison-ps/astronomy_app/tree/5ece9759f6aa49c7228d7564c0b7a38e94ceb55f). Os fontes são obtidos no repositório de origem. O suplemento contém scripts do estudo, patch dos testes, dependências, relatórios e os dados dos 16 casos.

## Reprodução em Windows PowerShell

Pré-requisitos: CPython **3.12.10** de 64 bits, Git e uv no PATH. A instalação requer acesso ao índice de pacotes ou aos artefatos em cache. As execuções trabalham com dados locais e respostas sintéticas.

Obtenha o suplemento na [versão v1.0.0](https://github.com/JHenrique404/tcc-astronomy-app-evidencias/tree/v1.0.0), por download do ZIP ou por clone da tag. Abra o PowerShell na pasta que contém este README e use outro diretório de saída para cada repetição.

~~~powershell
python --version
git --version
uv --version
$commit = '5ece9759f6aa49c7228d7564c0b7a38e94ceb55f'
git clone --no-checkout https://github.com/edison-ps/astronomy_app.git fonte
$archive = Join-Path (Get-Location).Path 'astronomy_app-5ece9759f6aa.zip'
git -C fonte archive --format=zip "--output=$archive" $commit
Get-FileHash -Algorithm SHA256 -LiteralPath $archive

$python312 = (Get-Command python).Source
uv venv --python $python312 .venv
uv pip install --python .\.venv\Scripts\python.exe -r .\dependencias-executadas.txt
uv pip freeze --python .\.venv\Scripts\python.exe

.\.venv\Scripts\python.exe .\reproduzir.py $archive .\execucao-local
$LASTEXITCODE
~~~

O SHA-256 do ZIP obtido neste ambiente é `82c2685858cc51883804c55f09b4e6536f680514d2982020ee628b2508161be4`. O reprodutor confere o commit e o SHA-256 de cada arquivo. Versões diferentes de Git podem produzir outro hash externo para o ZIP.

O programa extrai duas cópias. Aplica `git apply <caminho-do-pacote>/ajuste-testes.patch` na segunda e confere que apenas `tests/test_conversions.py` foi modificado. Nas duas execuções da suíte, carrega pytest-cov e o bloqueador de conexões. Na complementar, aponta `PYTHONPATH` para os fontes originais e os scripts, desabilita a carga automática de plugins e carrega `bloqueio_rede`.

| Execução | Aprovados | Falhas | Código do pytest |
| --- | ---: | ---: | ---: |
| Suíte original | 316/318 | 2 | 1 |
| Suíte com patch de testes | 318/318 | 0 | 0 |
| Complementar | 11/16 | 5 | 1 |

O reprodutor retorna **0** quando confirma os IDs, estados, cobertura e preservação dos fontes. Nas duas execuções da suíte, a cobertura esperada é 436/442 linhas e 74/78 desfechos de ramos. Cada sessão registra zero chamadas a `socket.connect` e `connect_ex`, os dois métodos instrumentados no processo de teste. Uma sessão de controle separada registra duas tentativas deliberadas, uma para cada método.

## Onde conferir

- `proveniencia.json` registra o commit, o ambiente histórico da coleta e os hashes dos fontes.
- `manifesto-sha256.json` registra os hashes dos artefatos do suplemento.
- `dados/comparacoes-astropy.json` contém entradas, referências, saídas, erros, tolerâncias e IDs das nove comparações.
- `dados/casos-complementares.json` identifica as expectativas, entradas e resultados dos 16 casos, incluindo os cinco IDs que devem falhar.
- `relatorios/` guarda os relatórios de referência e o resumo da reprodução.
- `execucao-local/` recebe os relatórios e valores gerados na sua execução.

- **Nota histórica:** `contexto-historico.txt` preserva o conteúdo recuperado do [commit inicial](https://github.com/edison-ps/astronomy_app/blob/4b3714019095771f8b1ee7fddf7291e944e58f41/CONTEXTO_SESSAO.md), com o caminho local substituído por um rótulo.
- As pastas de relatório incluem os metadados históricos de execução, com os diretórios locais identificados por rótulos.
- Os relatórios navegáveis de cobertura em HTML são gerados em `execucao-local/original/htmlcov/index.html` e `execucao-local/ajustada/htmlcov/index.html` quando o reprodutor é executado.
