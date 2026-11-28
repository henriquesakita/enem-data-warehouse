# enem-data-warehouse

Data warehouse dos microdados do ENEM em PostgreSQL 16. O projeto cobre a
modelagem dimensional, a carga dos arquivos oficiais do Inep, as checagens de
qualidade, o custo das consultas e a análise dos resultados.

O recorte carregado inclui 2019, 2023, 2024 e 2025, com 18,2 milhões de
inscrições. O pipeline conhece os layouts de 2015 a 2025; os quatro anos com
dados em `data/raw` são os que aparecem nos resultados abaixo.

## O que o repositório demonstra

- Modelo em galáxia, com duas tabelas fato compartilhando dimensões conformadas.
- ETL em Python com `COPY`, staging `UNLOGGED` e carga idempotente por chave
  natural.
- 30 checagens de qualidade executáveis por linha de comando.
- Particionamento por ano, índices pensados para os recortes analíticos e
  medição com `EXPLAIN (ANALYZE, BUFFERS)`.
- 12 consultas analíticas com a saída real versionada em `results/`.
- CI que roda lint, testes unitários, valida o schema e carrega as quatro
  amostras (2019, 2023, 2024 e 2025) em um PostgreSQL limpo, além de rodar
  as checagens de qualidade e as consultas analíticas.

## Fonte dos dados

Microdados públicos do ENEM, publicados pelo Inep em
<https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/enem>.

| Período | Arquivo | Formato |
| --- | --- | --- |
| 2015-2023 | `MICRODADOS_ENEM_YYYY.csv` | um CSV por ano, com `NU_INSCRICAO` ligando perfil e resultado |
| 2024-2025 | `PARTICIPANTES_YYYY.csv` + `RESULTADOS_YYYY.csv` | dois arquivos por ano, sem chave de ligação |

Os arquivos usam `;` como separador, codificação latin-1 e vírgula decimal nos
campos numéricos. Nada disso é versionado: o `.gitignore` bloqueia `data/raw/`
e mantém apenas uma amostra pequena e anonimizada em `data/sample/`.

## Privacidade e dados

- Nenhum arquivo bruto do Inep é versionado. `data/raw/`, `.env` e o cluster
  local ficam no `.gitignore`.
- A amostra em `data/sample/` é gerada por `scripts/sample.py` a partir dos
  microdados públicos, mas `NU_INSCRICAO`, `NU_SEQUENCIAL` e as marcações de
  resposta (`TX_RESPOSTAS_*` e `TX_GABARITO_*`) são substituídos por valores
  sintéticos. Os demais campos continuam sendo os microdados públicos do Inep;
  a amostra não adiciona informação nova. Ela documenta o layout e alimenta o
  teste de fumaça do CI; não serve para análise.
- As consultas e os CSVs em `results/` são agregados. Nenhuma linha individual
  é publicada; as consultas de escola e município aplicam piso de 30 e 1.000
  participantes, respectivamente.
- As views não expõem os identificadores de inscrição. Eles ficam nas tabelas
  fato, onde são necessários para a carga e para a ligação de 2015-2023.
- O log de carga guarda apenas o tipo e o SQLSTATE do erro, sem copiar valores
  da linha que falhou.
- Em 2024 e 2025 o próprio Inep removeu a chave de ligação entre perfil e
  resultado (LGPD); o modelo preserva essa separação.
- As credenciais do `.env.example` e do `docker-compose.yml` são apenas para
  desenvolvimento local.

## Modelo dimensional

Duas tabelas fato no mesmo grão de inscrição, mas com ciclos de vida
diferentes: o perfil socioeconômico é publicado em um arquivo e o resultado em
outro. Em vez de uma fato larga, o modelo separa o que é perfil do que é nota e
compartilha as dimensões.

```mermaid
erDiagram
    dim_tempo ||--o{ fato_participante : ano
    dim_tempo ||--o{ fato_resultado : ano
    dim_tempo ||--o{ dim_escola : ano_referencia
    dim_candidato ||--o{ fato_participante : sk_candidato
    dim_candidato |o--o{ fato_resultado : sk_candidato
    dim_socioeconomico |o--o{ fato_participante : sk_socioeconomico
    dim_socioeconomico |o--o{ fato_resultado : sk_socioeconomico
    dim_localidade |o--o{ fato_participante : sk_localidade
    dim_localidade |o--o{ fato_resultado : sk_localidade
    dim_escola |o--o{ fato_resultado : sk_escola
    ref_uf ||--o{ dim_localidade : uf

    dim_tempo {
        smallint ano PK
        smallint decada
        boolean eh_ano_pandemia
    }
    dim_candidato {
        bigint sk_candidato PK
        text chave UK
        text sexo
        text faixa_etaria
        text cor_raca
        text rede_escola
        text trajetoria_ensino_medio
        text situacao_conclusao
        smallint anos_desde_conclusao
        boolean treineiro
    }
    dim_socioeconomico {
        bigint sk_socioeconomico PK
        text chave UK
        text escolaridade_pai
        text escolaridade_mae
        smallint renda_faixa_ordinal
        smallint qtd_moradores
        boolean tem_internet
        boolean tem_computador
    }
    dim_localidade {
        bigint sk_localidade PK
        integer codigo_municipio
        text municipio
        char uf
        text regiao
    }
    dim_escola {
        bigint sk_escola PK
        smallint ano_referencia
        bigint codigo_escola
        text dependencia
        text localizacao
    }
    fato_participante {
        smallint ano PK
        bigint nu_inscricao PK
        bigint sk_candidato FK
        bigint sk_socioeconomico FK
        bigint sk_localidade FK
    }
    fato_resultado {
        smallint ano PK
        bigint nu_registro PK
        bigint sk_localidade FK
        bigint sk_escola FK
        bigint sk_candidato FK
        smallint presenca_cn
        smallint presenca_ch
        smallint presenca_lc
        smallint presenca_mt
        numeric nota_cn
        numeric nota_ch
        numeric nota_lc
        numeric nota_mt
        numeric nota_redacao
    }
```

Decisões que valem explicação:

- **Duas fatos, não uma.** O grão é o mesmo (uma inscrição), mas o Inep separa
  os arquivos a partir de 2024. Manter duas fatos deixa a carga independente
  por arquivo e preserva o modelo quando a ligação não existe.
- **`fato_resultado` sem `sk_candidato` em 2024 e 2025.** Por proteção de dados,
  os arquivos `PARTICIPANTES` e `RESULTADOS` desses anos não compartilham
  identificador. O fato fica com as chaves estrangeiras nulas e a análise
  socioeconômica desses anos é feita só no nível agregado.
- **Mini-dimensão de perfil.** `dim_candidato` agrupa combinações de atributos
  demográficos, em vez de ter uma linha por inscrição. A `chave` contém todos os
  campos armazenados, inclusive o tipo de escola; sem isso, dois perfis
  diferentes caem na mesma linha e o atributo perdido vira o primeiro que
  chegou.
- **`dim_escola` escopada por ano.** O código da escola é mascarado pelo Inep
  quando a escola tem menos de 10 participantes, então o mesmo código não
  representa a mesma escola entre anos. A dimensão tem `ano_referencia` e a
  unicidade é `(ano_referencia, codigo_escola)`.
- **Renda como código e ordinal.** As faixas em reais mudam a cada edição.
  Guardar o código original (`A` a `Q`) e um ordinal de 1 a 17 permite comparar
  a posição relativa entre anos sem inventar uma renda média.
- **Particionamento por ano.** `fato_resultado` é particionada por `ano`, o que
  permite poda de partição nas consultas por edição. `fato_participante` fica
  inteira, porque é mais estreita e quase sempre é lida junto com o perfil.

## Cobertura carregada

| Ano | Layout | Linhas por fato | Perfil ligado ao resultado | Escola identificada |
| --- | --- | ---: | --- | ---: |
| 2019 | arquivo único | 5.095.171 | sim | não |
| 2023 | arquivo único | 3.933.955 | sim | não |
| 2024 | participantes + resultados | 4.332.944 | não (LGPD) | 36,1% |
| 2025 | participantes + resultados | 4.810.772 | não (LGPD) | 36,1% |
| **Total** | | **18.172.842** | | |

Dimensões: 1.811 municípios de prova, 59.304 escolas em 2024-2025, 92.947
perfis de candidato e 61.390 combinações socioeconômicas.

A escola só aparece em 2024 e 2025 porque é nesses arquivos que o campo
`CO_ESCOLA` existe; nos arquivos de 2019 a 2023 ele não está presente. O que
existe nesses anos é `TP_ESCOLA`, que informa a rede (pública ou privada) de
quem concluiu o ensino médio no ano.

## Como reproduzir

Pré-requisitos: Python 3.12 e PostgreSQL 16. O caminho mais simples é o
`docker-compose.yml`:

```bash
docker compose up -d
cp .env.example .env
python -m venv .venv
.venv/bin/pip install -r requirements.txt
```

No Windows, os comandos equivalentes usam `.venv\Scripts\`.

Baixar e extrair os microdados:

```bash
python scripts/download.py --anos 2019 2023 2024 2025 --extract
```

O zip de 2025 usa compressão Deflate64 em `RESULTADOS_2025.csv`, que o
`zipfile` do Python não lê. O script usa o 7-Zip portátil em `.tools/7zip/`
quando ele existe; sem isso, a extração desse ano falha. O download é retomável
e valida o tamanho e a integridade do zip antes de reutilizá-lo.

Criar o schema e carregar:

```bash
python scripts/setup.py --drop --sem-indices
python scripts/load.py --todos --otimizar
```

`--sem-indices` e `--otimizar` removem os índices secundários durante a carga e
os recriam no fim, o que reduz bastante o tempo em bases desse tamanho. Para
carregar um ano só, use `--ano 2023`. Para testar o pipeline sem esperar horas,
use `--limit 100000`.

A carga usa `ON CONFLICT DO NOTHING`: rodar o mesmo ano de novo não duplica
nada, mas também não atualiza linhas existentes. Se a lógica de transformação
mudar, recrie o schema com `--drop` antes de recarregar.

Depois da carga:

```bash
python scripts/quality.py          # 30 checagens
python scripts/run_queries.py      # saidas em results/
python scripts/benchmark.py        # tempos em benchmarks/
python scripts/sample.py           # amostra em data/sample/
pytest                             # testes unitarios
```

Também há um `Makefile` com alvos `setup`, `load ANO=2019`, `load-all`,
`sample`, `quality`, `queries`, `lint`, `test` e `smoke`.

O `.env.example` traz as variáveis de conexão. O padrão é `localhost:5432`,
banco `enem`, usuário `postgres`.

## Fluxo de carga

```mermaid
flowchart LR
    A["Microdados INEP<br/>ZIP/CSV"] --> B["scripts/download.py"]
    B --> C["data/raw/ano/"]
    C --> D["scripts/load.py"]
    D --> E["staging UNLOGGED<br/>1 coluna por campo CSV"]
    E --> F["dimensões<br/>candidato, socio, localidade, escola"]
    E --> G["fatos<br/>participante, resultado"]
    F --> H["sql/02_views.sql"]
    G --> H
    H --> I["queries/*.sql"]
    I --> J["results/*.csv"]
```

As transformações rodam em transação por ano para dimensões e fatos; em falha,
o `carga_log` recebe o erro resumido (tipo/SQLSTATE) sem copiar valores da
linha.

O mapeamento coluna original → DW está em [`docs/dicionario_dados.md`](docs/dicionario_dados.md).

## Consultas

| Arquivo | Pergunta |
| --- | --- |
| `01_participacao_por_uf.sql` | A taxa de comparecimento varia quanto entre as UFs? |
| `02_media_por_uf.sql` | Quais UFs tiveram as maiores médias em 2023? |
| `03_renda_e_desempenho.sql` | Quanto a renda familiar se associa ao desempenho? |
| `04_rede_publica_privada.sql` | Qual é a diferença entre a rede pública e a privada? |
| `05_cor_raca_e_desempenho.sql` | Como o desempenho varia por cor/raça declarada? |
| `06_status_da_redacao.sql` | Qual é o efeito do status da redação na nota? |
| `07_presenca_por_area.sql` | Presença e nota mudam entre as quatro áreas? |
| `08_municipios_destaque.sql` | Quais municípios têm os melhores resultados? |
| `09_treineiros.sql` | Treineiros e concluintes têm desempenhos diferentes? |
| `10_serie_historica.sql` | Como evoluíram as médias entre as edições? |
| `11_escolas_destaque.sql` | Quais escolas tiveram os melhores resultados em 2024-2025? |
| `12_renda_rede_e_desempenho.sql` | A diferença entre rede pública e privada se mantém dentro da mesma faixa de renda? |

A saída completa de cada uma está em `results/`, em CSV com separador `;` e
vírgula decimal, pronto para abrir no Excel em português. Todas são agregações:
não há linha individual nos resultados. Alguns recortes:

**Renda e desempenho (2019 e 2023).** A média geral sobe de forma monotônica
com a faixa de renda. Em 2019, a diferença entre a menor faixa (A) e a maior (Q)
é de 164,3 pontos; em 2023, de 165,5 pontos. A nota de redação acompanha: 502,0
contra 746,3 em 2019.

**Cor/raça (2019 e 2023).** Em 2019, a média de quem se declara branco é 548,7 e
a de quem se declara indígena é 475,6, uma diferença de 73,1 pontos. Em 2023, a
distância aumenta: 568,9 contra 479,2, ou 89,7 pontos.

**Rede pública e privada.** A definição de rede muda entre os períodos, então
os números abaixo não formam uma série comparável.

- **2019 e 2023 (TP_ESCOLA, autodeclarada por concluintes):** a média geral da
  rede privada foi 604,1 contra 504,4 da pública em 2019 (+99,7 pontos), e
  616,1 contra 515,8 em 2023 (+100,3). A cobertura foi de 39,9% e 38,5% dos
  participantes com as cinco notas.
- **2024 e 2025 (dependência administrativa da escola identificável):** 614,1
  contra 510,8 em 2024 (+103,3) e 610,5 contra 503,1 em 2025 (+107,3), com
  cobertura de 36,1% em ambos os anos.

A diferença entre os dois períodos mistura mudança de metodologia com viés de
seleção: em 2024-2025 a rede só é observada quando a escola é identificável.

**Série histórica.** Entre os participantes presentes nos quatro dias e com as
cinco notas, a média geral foi 522,6 em 2019, 540,6 em 2023, 539,3 em 2024 e
531,7 em 2025. A comparação é descritiva: a composição de quem faz a prova muda
a cada ano.

**Redação.** Em 2019, 96,34% das redações não tiveram problema de correção e 53
tiraram nota 1000. Em 2023, 95,83% e 60 notas 1000.

**Presença.** Em 2019, 77,0% compareceram ao primeiro dia (Ciências Humanas e
Linguagens) e 72,8% ao segundo (Ciências da Natureza e Matemática). Em 2025,
71,9% e 67,8%.

## Benchmarks

`scripts/benchmark.py` roda cada consulta com `EXPLAIN (ANALYZE, BUFFERS)`, usa
a primeira execução como aquecimento e reporta a mediana de três execuções. A
tabela completa fica em `benchmarks/RESULTS.md` e os dados brutos em
`benchmarks/results.json`.

| consulta | linhas | planejamento (ms) | execução mediana (ms) | buffers |
| --- | ---: | ---: | ---: | ---: |
| `01_participacao_por_uf.sql` | 108 | 2,00 | 17.711,76 | 2.833.661 |
| `02_media_por_uf.sql` | 27 | 1,25 | 4.531,78 | 508.899 |
| `03_renda_e_desempenho.sql` | 34 | 1,97 | 27.158,79 | 1.105.266 |
| `04_rede_publica_privada.sql` | 12 | 3,79 | 48.105,21 | 3.408.801 |
| `05_cor_raca_e_desempenho.sql` | 12 | 1,86 | 28.005,30 | 1.156.671 |
| `06_status_da_redacao.sql` | 32 | 2,14 | 8.006,03 | 1.802.612 |
| `07_presenca_por_area.sql` | 16 | 1,35 | 10.688,02 | 2.060.134 |
| `08_municipios_destaque.sql` | 20 | 0,84 | 3.856,25 | 704.889 |
| `09_treineiros.sql` | 4 | 1,21 | 9.154,80 | 1.105.108 |
| `10_serie_historica.sql` | 4 | 2,73 | 56.931,26 | 1.287.756 |
| `11_escolas_destaque.sql` | 40 | 1,52 | 8.729,23 | 1.544.437 |
| `12_renda_rede_e_desempenho.sql` | 34 | 1,84 | 9.464,24 | 2.606.525 |

Os tempos foram medidos em um PostgreSQL 16.2 local, com um AMD A10-9700E de
quatro núcleos e 7,8 GB de RAM, sobre as 18,2 milhões de inscrições, com
`--repetir 3` (uma execução de aquecimento descartada, mediana de três medições),
após recarga completa no schema atual. Servem para comparar as consultas entre si e
para acompanhar o efeito de índices e reescritas, não como referência absoluta
de hardware.

A consulta 04 é a mais cara porque resolve a rede por dois caminhos (dimensão de
candidato até 2023 e dimensão de escola em 2024-2025) e lê todos os anos. As
consultas 02 e 08 são as mais baratas, porque filtram um único ano antes de
agregar: o plano da 02 toca só a partição `fato_resultado_2023`, enquanto a 04,
sem filtro de ano, percorre partições de todos os anos carregados. A 07 foi
reescrita para agregar antes de aplicar o `LATERAL`; a versão anterior
quadruplicava as linhas e levava cerca de 44 s.

As consultas 03, 05 e 10 usam `percentile_cont` para mediana/percentis, o que
exige ordenação dos valores por grupo; isso aumenta o custo em relação às
versões que calculavam apenas médias. O benchmark define `work_mem = '256MB'`
na sessão para reduzir risco de ordenação em disco.

## Qualidade de dados

`scripts/quality.py` executa `sql/04_quality_checks.sql` e retorna código de
saída 1 se alguma checagem falhar, o que permite usar o script em CI. As 30
checagens cobrem:

- unicidade das chaves das dimensões e dos registros das fatos;
- domínios de nota (0 a 1000), presença (0 a 2), renda (1 a 17) e escolaridade
  (1 a 7);
- coerência entre presença e nota: ausente sem nota, presente com nota;
- integridade referencial das fatos contra localidade, escola e UF;
- contagem igual entre as duas fatos em cada ano;
- cobertura mínima de cada ano;
- o efeito da LGPD: `sk_candidato` nulo em 2024 e 2025.

Resultado da última execução: **30 checagens, 0 falhas**.

## Estrutura do repositório

```
.
├── .github/workflows/ci.yml   # lint, testes, schema e carga da amostra
├── benchmarks/                # tempos medidos por consulta
├── data/sample/               # amostra anonimizada dos CSVs, versionada
├── queries/                   # 11 consultas analíticas
├── results/                   # saída real das consultas em CSV
├── scripts/
│   ├── db.py                  # conexão e utilitários
│   ├── download.py            # download e extração dos zips do Inep
│   ├── setup.py               # schema, referência, views e índices
│   ├── load.py                # staging, dimensões e fatos
│   ├── quality.py             # checagens de qualidade
│   ├── run_queries.py         # executa as consultas e grava results/
│   ├── benchmark.py           # EXPLAIN ANALYZE
│   └── sample.py              # amostra dos microdados
├── sql/
│   ├── 00_schema.sql          # tabelas, partições e comentários
│   ├── 01_reference.sql       # dim_tempo e ref_uf
│   ├── 02_views.sql           # camada semântica
│   ├── 03_indexes.sql         # índices
│   └── 04_quality_checks.sql  # checagens
└── tests/                     # testes unitários e de integração
```

## Limitações

- **2024 e 2025 não ligam perfil e nota.** É uma decisão do Inep, não do modelo.
  Perguntas como "renda versus nota" ficam restritas a 2019 e 2023.
- **A rede não é comparável entre períodos.** Em 2019 e 2023, `TP_ESCOLA`
  é autodeclarado por concluintes do ensino médio; em 2024 e 2025, a rede vem
  da dependência administrativa da escola e só existe quando `CO_ESCOLA` é
  identificável (~36% dos participantes). A consulta 04 separa os períodos e
  mostra a cobertura; não trate a diferença 2019-2025 como série contínua.
- **Média simples das cinco notas.** É uma medida descritiva, não a nota oficial
  do ENEM, que usa a TRI por área e trata as notas de forma independente.
- **2015 a 2018 e 2020 a 2022 têm layout mapeado, mas não carregados.** As
  regras estão em `scripts/load.py`, mas a carga exercitada neste repositório
  cobre 2019, 2023, 2024 e 2025. Os anos 2020-2022 (pandemia) e 2015-2018 não
  foram carregados por custo de armazenamento/processamento e porque os arquivos
  não estão em `data/raw`; a coluna `eh_ano_pandemia` existe em `dim_tempo`,
  mas só terá efeito quando esses anos forem carregados.
- **Sem dados pessoais.** O projeto usa apenas os microdados públicos, sem
  tentativa de reidentificação.

## Licença

Código sob MIT. Os microdados pertencem ao Inep e seguem os termos do órgão.
