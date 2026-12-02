# Roadmap e etapas de aprovação

| Fase | Entrega | Onde | Status |
|---|---|---|---|
| 0 | Estrutura do repositório, documentação, scripts nuvem/Windows | Nuvem | ✅ feito |
| 1 | Teste técnico: Blender sem interface, VRM com esqueleto, caminhada/gesto/expressões, câmera, render EEVEE — prévia em `docs/media/tech_test_preview.mp4` (480×270, ~10 min de render na CPU) | Nuvem | ✅ feito (aguardando sua avaliação) |
| 2 | Bíblia da série, mitologia, 8 fichas de personagem, 6 cenários, identidade visual, 12 episódios em 3 arcos, regras de continuidade — ver `docs/bible/BIBLIA.md` | Nuvem | ✅ **APROVADA** em 02/12/2026 (conceitos; modelos 3D não incluídos) |
| 3 | Biblioteca de movimentos ampliada (correr, lutar, sentar, virar, olhar, pegar objetos), pés sem deslizar (IK), física de cabelo/roupa (spring bones) | Nuvem | ✅ concluída — **aguardando sua aprovação** (relatório: `docs/fase3/RELATORIO_TECNICO.md`) |
| 3.1 | Compatibilidade de modelos: verificador VRM, pés pela malha, física por categoria, IK/proporções, testes com 4 modelos | Nuvem | ✅ concluída — **aguardando sua aprovação** (`docs/fase3_1/`) |
| 4 | Visual: cenários mais ricos, névoa volumétrica, céu pintado, partículas, pós-processamento | Nuvem (preview) + Windows (final) | ⏸ |
| 5 | Áudio: vozes locais (Piper TTS), lip sync (Rhubarb), música/efeitos livres, mixagem | Nuvem | ⏸ |
| 6 | Windows: setup, render 1080p na GTX 1660 Super, medir tempo por quadro | Windows | ⏸ quando você voltar para casa |
| 7 | Elenco definitivo no VRoid Studio (Windows) substituindo a dublê Seed-san | Windows | ⏸ |
| 8 | Primeiro episódio curto | Ambos | ⏸ só com aprovação explícita |

## Decisões registradas
- **02/12/2026:** YAMIKAZE é um universo **original e independente**. Não se conecta a nenhum outro projeto, jogo ou franquia
  nem reutiliza mitologia, geografia, personagens ou história de outros projetos. Ninja e Mago permanecem como conceitos
  de gameplay (classes), sem vínculo de divulgação.
- **02/12/2026:** a usuária escolheu seguir com a proposta original: Amaori, Kurohami, Centelha, Oito Fios; Akane e Haru
  como protagonistas; os 8 personagens; os 6 cenários; os 3 arcos e os 12 episódios. **Tudo continua como PROPOSTA até a
  aprovação final** — nada de modelos, fase 3 ou episódios antes disso.
- **02/12/2026:** registrada a ideia de longo prazo **SIDONIA** (saga futura, só após o fim definitivo de YAMIKAZE) em
  `docs/FUTURE_UNIVERSE.md`. Não é canon, não entra na Fase 2 e não gera conteúdo até pedido explícito.

- **02/12/2026:** **Fase 2 aprovada** item a item pela autora (10 itens, incluindo os 8 personagens). A aprovação cobre a
  bíblia narrativa e os conceitos visuais, **não** os modelos 3D finais (cada modelo terá aprovação própria, `model_approval`).
  Mitologia e acontecimentos aprovados só mudam com autorização explícita. Fase 3 aguarda autorização.
- **02/12/2026:** **revisão dos protagonistas** pedida pela autora (nova direção oficial): Haru = garoto de cabelo branco,
  origem humilde de vilarejo, tranquilo e resistente; Akane = garota de família nobre, criada com conforto, meiga e curiosa,
  que aprende a se virar. Os dois crescem um com o outro; relação lenta (amizade → confiança → possível sentimento).
  Fichas de Akane e Haru voltam a **proposta (v2)** com histórico preservado; pendências C1–C5 registradas nas fichas.
  Demais personagens, mitologia e acontecimentos sem alteração.
- **02/12/2026:** decisões da autora sobre a revisão: **C1 aceito** (casa nobre; Hisae a criou na mansão herdada),
  **C2 aprovado** (traje nobre EP01–03; traje ninja + tantō no EP04, novo evento de continuidade), **C3 aprovado**
  (fios dourado-luminosos; trava `mecha_branca` → `fios_dourados` no EP08/EP12), **C4 trocado** (EP02: Haru chega calmo
  comendo bolinho de arroz), **C5 aprovado** (EP01: despertar instintivo e descontrolado; Haru a salva). Equilíbrio da dupla
  e "sem romance declarado na 1ª temporada" viram regras em `story/continuity.yaml` (grupo `dupla`).
- **02/12/2026:** **v2 de Akane e Haru APROVADA** pela autora (commit 483c384), junto com as regras de continuidade da dupla
  (crescimento dos dois, respeito mútuo às origens, sem romance declarado na 1ª temporada). **Fase 2 concluída.**
- **02/12/2026:** **Fase 3 autorizada** (base `d08b145`) e executada com a dublê técnica Seed-san: motor de movimento com
  pés presos + IK, 15 ações, física secundária (spring bones do VRM), 37 testes, 9 demonstrações. Aguarda aprovação.
- **02/12/2026:** **Fase 3.1 autorizada** (compatibilidade de modelos) e executada. O 2º modelo de teste (pixiv) fica fora
  do repositório (`assets/_external/`). Nenhum personagem definitivo criado. Aguarda aprovação.

## Aprovação da Fase 2 (checklist) — APROVADO em 02/12/2026
Aprovação da bíblia narrativa e dos conceitos visuais. **Não inclui modelos 3D finais.**

- [x] 1. Título e posição: "YAMIKAZE — O Selo Partido", universo original e independente
- [x] 2. Mitologia: Amaori, Kurohami, Centelha, Oito Fios; linha do tempo
- [x] 3. Sistema de poder: Ninja (Caminho da Sombra), Mago (Caminho do Selo), "Luz e Sombra", custo de memória
- [x] 4. Facções e criaturas: Clã Shiranami, Academia do Selo Lunar, Corte Cinzenta, Povo de Kazahana, Utsuro
- [x] 5. Fichas (conceitos):
  - [x] Akane Shiranami — **v2 aprovada** (C1/C2/C5)
  - [x] Haru Tsukishiro — **v2 aprovado** (C3/C4)
  - [x] Tsumugi
  - [x] Mestra Oboro Kiyose
  - [x] Jin Kurogane
  - [x] Xogum Cinzento
  - [x] Mukuro
  - [x] Vovó Hisae
- [x] 6. Cenários: Kazahana, Academia, Floresta de Bambu, Santuário Tsukimori, Fortaleza do Sol Negro, Fenda do Eclipse
- [x] 7. Identidade visual: paletas, 5 climas de iluminação, referências, câmera, VFX
- [x] 8. Temporada 1: 3 arcos e 12 episódios de ~75 s (estrutura; roteiros/episódios não autorizados)
- [x] 9. Regras de continuidade
- [x] 10. Público e classificação: 12+, sem sangue
