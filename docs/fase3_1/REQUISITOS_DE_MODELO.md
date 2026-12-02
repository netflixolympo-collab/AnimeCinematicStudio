# Requisitos de modelo VRM (Fase 3.1)

Todo modelo passa por `python -m pipeline check-model <arquivo.vrm>` antes de ser animado. **ERRO** recusa o modelo;
**AVISO** permite usar, mas indica algo a corrigir ou conferir.

## Exportação do VRoid Studio (para os futuros personagens)
1. **VRM 1.0** (Exportar → VRM → versão 1.0). VRM 0.x é recusado: nele a pipeline perderia rosto e física.
2. **T-pose** (padrão do VRoid), de frente, sem rotação nem escala aplicadas depois.
3. **Licença**: autoria própria, permitindo modificação (a animação modifica a pose). Para YAMIKAZE, que tem combate,
   permitir uso violento.
4. **Física**: manter cabelo, saia, mangas e acessórios com "balanço"; **adicionar colisores** às cadeias de roupa
   solta (mangas, cachecol), senão podem atravessar o corpo.
5. **Expressões**: manter as predefinições (piscar, alegria, raiva, tristeza, relaxado, surpresa, a/i/u/e/o).

## O que o verificador confere
| Área | ERRO (recusa) | AVISO |
|---|---|---|
| Arquivo | não é GLB/VRM; não tem extensão VRM | — |
| Versão | VRM 0.x | — |
| Licença | modificação proibida; licença 0.x "não editável" | licença personalizada (revisar à mão); sem uso violento; não comercial |
| Ossos | falta osso obrigatório (quadril, coluna, cabeça, pernas, pés, braços, mãos) | opcionais ausentes (peito, pescoço, ombros, dedos dos pés) |
| Pose | braços > 15° da horizontal; pernas > 10° da vertical; espelhado; pés não apontam para −Y | T-pose imperfeita (5–15°) |
| Escala | objeto do esqueleto com escala ≠ 1 ou rotacionado; altura fora de 0,5–3 m | altura fora de 1,0–2,3 m (faixa testada); pernas assimétricas |
| Rosto | — | sem piscada; expressões faltando |
| Física | — | junta de comprimento ~0 (fica fora); cadeia sem colisor |
| IK | joelho não calibra (fica fora do plano da perna) | — |

## Categorias de física (detectadas pelo nome; podem ser fixadas na ficha técnica em `spring_categories`)
| Categoria | Nomes reconhecidos | Amortecimento mínimo | Rigidez | Limite |
|---|---|---|---|---|
| cabelo | hair, bang, ponytail | 0,75 | ×1,3 | 120° |
| saia | skirt, upperleg, coat | 0,50 | ×1,0 | 130° |
| manga | sleeve, upperarm, lowerarm | 0,40 | ×1,0 | 110° |
| cachecol | scarf, muffler, cachecol | 0,30 | ×0,8 | 160° |
| acessório | (demais) | 0,40 | ×1,0 | 100° |
