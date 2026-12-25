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

A memória segue a norma ou a literatura; a comparação refaz a conta com as escolhas do GEO5.

* **Cargas:** não há projeto e serviço. Na comparação, todas as cargas entram em todas as verificações.
* **Schmertmann:** iq = (1 − H/V)^m e iγ = (1 − H/V)^(m − 1). A memória usa m + 1 no termo γ (Vesić).
* **Sobrecarga:** tensão efetiva na base contada do terreno original (hz). A memória conta do terreno acabado (d).
* **Skempton:** σv0 é a média das tensões efetivas na base e a 1,5·bef.
* **Água:** o empuxo não é descontado do peso da sapata e do reaterro, e o Cw2 de Meyerhof conta o nível d'água do terreno original.
  A memória desconta o empuxo e conta do terreno acabado.
* **Recalque:** diagramas de influência da sapata quadrada e da corrida, interpolados por lef/bef em cada profundidade.
* **Corrida:** χ = 3,5, zona de 4·b e expoente ml sempre. A memória interpola por L/b e usa mb.
* **Circular:** quadrado de mesma área, com 2·e tirado de um lado. A memória usa a área efetiva exata do círculo.
* **Momento na face do pilar:** o reaterro entra na reação do solo sem ser descontado por cima, e a maior tensão fica sempre na ponta do
  balanço. A memória desconta o peso e usa a tensão real.
* **Punção:** taxa de armadura sobre a altura total e momentos somados como vetores. Contorno que passa da borda fica aberto, com ramos
  retos até ela, e soma FSd·e do centroide do contorno. A memória usa o mesmo contorno, com soma direta (NBR 6118).
  O τRd1 do relatório saiu até 3,5 % menor que a expressão da norma no contorno a 0,75·d; a causa não foi identificada.

## Travamento na importação

A janela "Adding or updating tests" às vezes não fecha. O programa prende o GEO5 a um núcleo do processador durante a importação
e confirma com uma tecla solta. Se ainda travar, fecha a janela e importa de novo.

`python testes/ref_geo5.py` repete a comparação com os relatórios guardados, sem abrir o GEO5.
