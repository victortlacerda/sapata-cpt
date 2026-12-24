# Como o programa conversa com o GEO5 (Spread Footing CPT)

O GEO5 não tem API. O programa abre os módulos do GEO5 2024 instalados no computador e preenche as telas como uma pessoa
faria, com a biblioteca **pywinauto**.

1. Solos, perfil e a configuração **Brasil** entram pelo Sheeting Check (File > Import) e passam por Edit > Copy data.
2. No Spread Footing CPT, Edit > Paste data into new project recebe esses dados.
3. Os ensaios entram em CPT > Import > Format GEF; o programa grava um arquivo GEF por ensaio.
4. O resto vai direto nas telas: Settings, Foundation, Geometry, Material, GWT, Load, Analysis e Dimensioning.
5. File > Print document grava o relatório em texto. O programa confere se os dados são os do caso e compara os resultados.

## Cuidados

* Não use o teclado nem o mouse enquanto o GEO5 trabalha.
* Só um programa usa o GEO5 por vez. O arquivo `geo5_testes\GEO5_EM_USO.lock`, na pasta do usuário, guarda a vez.
* O programa só fecha o GEO5 que ele mesmo abriu.

## O que o GEO5 faz, medido nos relatórios

* **Schmertmann:** iq = (1 − H/V)^m e iγ = (1 − H/V)^(m − 1). A memória usa m + 1 no termo γ (Vesić), a favor da segurança;
  a comparação usa o expoente do GEO5.
* **Skempton:** σv0 é a média das tensões efetivas na base e a 1,5·bef.
* **Recalque:** dois diagramas de influência, o da sapata quadrada e o da corrida, interpolados por lef/bef em cada profundidade.
* **Cargas:** o GEO5 não separa projeto de serviço. Na comparação, todas as cargas entram em todas as verificações.
* **Punção:** taxa de armadura sobre a altura total e momentos somados como vetores. A memória usa a soma direta da NBR 6118.

`python testes/ref_geo5.py` repete a comparação com os relatórios guardados, sem abrir o GEO5.
