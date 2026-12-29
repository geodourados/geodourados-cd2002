# Dourados-GEO 2002 — base cartográfica do CD

**Os dados deste repositório são os do CD DOURADOS-GEO 2002**, da Fundação Instituto de Planejamento
e Meio Ambiente de Dourados (IPLAN) / Prefeitura Municipal de Dourados-MS.

É uma base **histórica**, de 2002, sem atualização posterior. A base atual do município está em
[geodourados/mapabase](https://github.com/geodourados/mapabase).

## Como abrir

1. Baixe o repositório (`git clone` ou *Code > Download ZIP*).
2. Abra `Dourados_GEO_2002.qgz` no QGIS 3.44 ou superior.
3. Para imprimir, use os layouts **A3 - Município** e **A3 - Cidade** (menu *Projeto > Layouts*).
   Os PDFs prontos são `mapa_municipio.pdf` e `mapa_cidade.pdf`.

Funciona sem internet: todos os dados são locais.

## Conteúdo

| Arquivo | O que é |
|---|---|
| `shp/` | 430 shapefiles, um por camada original e tipo de geometria |
| `shp/_camadas.csv` | camada original, geometria, quantidade de feições e arquivo |
| `Dourados_GEO_2002.qgz` | projeto com nomes, cores, rótulos e layouts |
| `brasao.bmp` / `brasao.bpw` | brasão embutido no mapa original |
| `converter_max_shp.py` | conversor do formato original (`mapa.max`) para shapefile |
| `criar_projeto_qgis.py`, `layout_impressao.py` | geram o projeto QGIS e os layouts |

Campos: `ID` (objeto no arquivo original), `CHAVE` (código usado pelo programa), `CAMADA`,
e, conforme a geometria, `TEXTO`, `ANGULO`, `TAM` (altura estimada, em metros), `TIPO`, `SIMBOLO`, `RAIO`.

## Documentação

[documentacao.html](documentacao.html) descreve o que foi feito, as fontes usadas e as pendências
(baixe o arquivo e abra no navegador).

## Limitações

- **Sistema de referência:** SAD69 / UTM 21S (EPSG:29191). Os relatórios do MaxiCAD dos desenhos temáticos de 2002
  informam projeção UTM e elipsoide SAD 69; o fuso 21S foi deduzido das coordenadas. O mapa.max não traz essa
  informação e ainda não houve conferência sobre imagem de satélite.
- O formato original (MaxiCAD / dbMapa) não tem especificação pública. A conversão foi deduzida do arquivo
  e conferida visualmente em parte das camadas.
- As escalas de visibilidade e o tamanho dos textos são aproximações do programa original.
- As tabelas de atributos do CD (banco protegido por senha) não estão incluídas.

## Gerar de novo

Requer o `mapa.max` instalado pelo CD (não incluído aqui).

```
python-qgis-ltr.bat converter_max_shp.py mapa.max shp
python-qgis-ltr.bat criar_projeto_qgis.py shp Dourados_GEO_2002.qgz mapa.max
```
