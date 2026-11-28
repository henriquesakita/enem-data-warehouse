# Dicionário de dados

Mapeamento entre os microdados do Inep e o modelo dimensional do projeto. Os
nomes originais seguem os dicionários oficiais de cada ano; o DW normaliza
tipos, códigos e rótulos.

## Convenções

- Campos numéricos do CSV chegam como texto com vírgula decimal; o loader
  converte com `safe_*` e grava `NULL` quando o valor é inválido.
- Códigos categóricos viram rótulos textuais nas dimensões (ex.: `TP_SEXO`
  `M`/`F` vira `Masculino`/`Feminino`).
- `NU_INSCRICAO` (2015-2023) e `NU_SEQUENCIAL` (2024-2025, resultados) são
  identificadores do Inep. Ficam nas tabelas fato para carga/join; as views
  analíticas não os expõem.

## Identificação e tempo

| Coluna original | Tabela/coluna DW | Observação |
| --- | --- | --- |
| `NU_INSCRICAO` | `fato_participante.nu_inscricao`, `fato_resultado.nu_registro` (2015-2023) | Chave natural por ano. |
| `NU_SEQUENCIAL` | `fato_resultado.nu_registro` (2024-2025) | Não liga com participantes. |
| `NU_ANO` | `fato_*.ano`, `dim_tempo.ano` | Particionamento e calendário. |

## Candidato (`dim_candidato`)

| Coluna original | Coluna DW | Observação |
| --- | --- | --- |
| `TP_SEXO` | `sexo` | Masculino/Feminino. |
| `TP_FAIXA_ETARIA` | `faixa_etaria` | Código 1-20 mapeado para faixa. |
| `TP_COR_RACA` | `cor_raca` | 0-6 conforme dicionário. |
| `TP_ESTADO_CIVIL` | `estado_civil` | 0-4. |
| `TP_NACIONALIDADE` | `nacionalidade` | 0-4. |
| `TP_ST_CONCLUSAO` | `situacao_conclusao` | Situação no ensino médio. |
| `TP_ANO_CONCLUIU` | `anos_desde_conclusao` | Código relativo original (0 vira `NULL`); não é ano-calendário. Em edições recentes o código máximo pode representar categoria aberta ("N anos ou mais"); trate como ordinal relativo, não como intervalo exato. |
| `TP_ESCOLA` | `rede_escola` | 2015-2023: tipo de escola do concluinte. |
| `Q023` | `trajetoria_ensino_medio` | 2024-2025: tipo de escola frequentada no ensino médio; conceito diferente de `TP_ESCOLA`. Códigos A-F conforme dicionário oficial. |
| `TP_ENSINO` | `tipo_ensino` | Regular/Especial. |
| `IN_TREINEIRO` | `treineiro` | Booleano. |

## Socioeconômico (`dim_socioeconomico`)

| Coluna original | Coluna DW | Observação |
| --- | --- | --- |
| `Q001` / `Q002` | `escolaridade_pai/mae`, `*_ordinal` | Ordinal 1-7; H vira `NULL`. |
| `Q006` (até 2023), `Q007` (2024+) | `renda_faixa_codigo`, `renda_faixa_ordinal` | Ordinal 1-17 para comparação entre anos. |
| `Q005` | `qtd_moradores` | Inteiro. |
| `Q024` (até 2023), `Q021` (2024+) | `tem_computador` | Booleano derivado. |
| `Q025` (até 2023), `Q020` (2024+) | `tem_internet` | Booleano derivado. |

## Localidade (`dim_localidade`)

| Coluna original | Coluna DW | Observação |
| --- | --- | --- |
| `CO_MUNICIPIO_PROVA` | `codigo_municipio` | Código IBGE. |
| `NO_MUNICIPIO_PROVA` | `municipio` | Nome do município. |
| `SG_UF_PROVA` | `uf` | UF de aplicação. |
| derivado de UF | `regiao` | Norte/Nordeste/... |

## Escola (`dim_escola`)

| Coluna original | Coluna DW | Observação |
| --- | --- | --- |
| `CO_ESCOLA` | `codigo_escola` | Código da escola; mascarado em 2024-2025 quando < 10 participantes. |
| `NO_MUNICIPIO_ESC` | `municipio` | Município da escola. |
| `CO_MUNICIPIO_ESC` | `codigo_municipio` |  |
| `SG_UF_ESC` | `uf` |  |
| `TP_DEPENDENCIA_ADM_ESC` | `dependencia` | Federal/Estadual/Municipal/Privada. |
| `TP_LOCALIZACAO_ESC` | `localizacao` | Urbana/Rural. |
| `TP_SIT_FUNC_ESC` | `situacao_funcionamento` | Situação da escola. |

A dimensão é escopada por `ano_referencia`. Em 2024-2025, o `CO_ESCOLA`
publicado é mascarado pelo Inep em escolas com menos de 10 participantes.

## Resultados (`fato_resultado`)

| Coluna original | Coluna DW | Observação |
| --- | --- | --- |
| `TP_PRESENCA_CN/CH/LC/MT` | `presenca_*` | 0=faltou, 1=presente, 2=eliminado. |
| `NU_NOTA_CN/CH/LC/MT` | `nota_*` | 0-1000, `numeric(6,2)`. |
| `NU_NOTA_REDACAO` | `nota_redacao` | 0-1000. |
| `TP_STATUS_REDACAO` | `status_redacao` | Código de situação da redação. |
| `TP_LINGUA` | `lingua_estrangeira` | 0=Inglês, 1=Espanhol. |

## Layouts por ano

| Período | Arquivos | Ligação perfil-nota |
| --- | --- | --- |
| 2015-2023 | `MICRODADOS_ENEM_YYYY.csv` | `NU_INSCRICAO` |
| 2024-2025 | `PARTICIPANTES_YYYY.csv` + `RESULTADOS_YYYY.csv` | Sem chave (LGPD) |
