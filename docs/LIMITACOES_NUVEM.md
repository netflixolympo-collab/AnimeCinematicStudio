# Limitações do ambiente de nuvem (medidas em 02/12/2026)

| Item | Situação | Consequência |
|---|---|---|
| GPU | Nenhuma (4 CPUs, 15 GB RAM) | EEVEE roda por software (Mesa llvmpipe): ~20 s de preparo + vários s/quadro em 480×270. Só prévias. |
| Blender com interface | Não existe | Usamos `bpy` (Blender como módulo Python, PyPI). Os `.blend` salvos abrem no Blender normal no Windows. |
| blender.org | Bloqueado pela rede | Instalação via PyPI (`bpy==5.3.0`), que funciona. |
| GitHub | Clone/leitura OK; API (`gh`) recusa a conta deste ambiente | O repositório precisa ser anexado à sessão para enviar (push). |
| Persistência | Contêiner efêmero | Tudo que importa precisa estar commitado e enviado ao GitHub. |
| Vídeo por IA, ComfyUI | Inviável (sem GPU) e/ou pago | Fora do escopo por padrão. |
| VRoid Studio | Só Windows/Mac, com interface | Elenco definitivo é criado no Windows (fase 7). |

Mensagens `EGL Error (0x3009) EGL_BAD_MATCH` no log são inofensivas: o Blender tenta contextos EGL até achar um que o Mesa aceita.
