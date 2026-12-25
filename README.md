# Sapata por CPT · GEO5 2024 Spread Footing CPT

Verifica sapatas com a resistência do solo medida em ensaio de cone (CPT), confere o resultado no GEO5 2024 (módulo
Spread Footing CPT) e gera a memória de cálculo em ABNT (PDF, Word e HTML).

## Como abrir

Dê dois cliques em `PROGRAMA_GEO5.bat`. A interface abre no navegador. Na primeira vez, instale as bibliotecas:

```
pip install -r requirements.txt
```

O cálculo manual e a memória funcionam sem o GEO5. A conferência precisa do GEO5 2024 instalado; veja [GEO5.md](GEO5.md).

## O que faz

* **Fundações**: sapata isolada centrada, isolada excêntrica, corrida e circular, escolhidas por figura.
* **Ensaios CPT**: um ou vários, colados como tabela ou lidos de arquivo de texto ou importados da planilha
  padrão .xlsx (botão para baixar na aba CPT; cada aba da planilha é um ensaio). O cálculo usa o ensaio mais
  desfavorável, a média ou um escolhido.
* **Capacidade de carga**: Meyerhof, Schmertmann ou Skempton; capacidade horizontal drenada ou não drenada.
* **Recalque**: Schmertmann, com a carga de serviço.
* **Armadura e punção**: NBR 6118:2023.
* **Desenho editável**: as medidas em verde são digitadas direto no corte; a vista 3D acompanha.
* **GEO5 confere**: preenche o Spread Footing CPT, lê o relatório e compara termo por termo.

## Limites

* O módulo do GEO5 também calcula com SPT e pressiômetro (PMT) e tem sapatas escalonadas e chanfradas. O app não cobre.
* Armadura da sapata circular e da base inclinada: não calculadas.
