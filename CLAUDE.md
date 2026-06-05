# YouTube Image Generator — MS Paint Style

Projeto para gerar imagens por cada timestamp de um guião YouTube, em estilo MS Paint / stickman / desenhos de principiante. 16:9 horizontal.

## Setup (já feito — não repetir a menos que algo falhe)

- **API**: Together AI, modelo `black-forest-labs/FLUX.1-schnell`
- **Preço**: $0.0027/imagem
- **API key**: guardada em `.env` como `TOGETHER_API_KEY`
- **Script**: `youtube-image-gen/generate_images.py`
- **Skill**: `~/.claude/skills/youtube-image-gen/SKILL.md`

## Workflow para gerar imagens

### Passo 1: Preparar o guião
Escrever um guião com timestamps no formato:
```
0:00 - Texto do narrador
0:05 - Mais texto
0:10 - ...
```

### Passo 2: Invocar a skill no Claude Code
```
/youtube-image-gen
[COLAR O GUIÃO AQUI]
```

### Passo 3: O Claude vai
1. Fazer parse dos timestamps
2. Gerar um prompt de imagem em estilo MS Paint para cada timestamp
3. Mostrar uma tabela com o resumo do que cada imagem vai conter
4. Pedir confirmação
5. Guardar `prompts.json` e correr `generate_images.py`
6. As imagens ficam em `./output/0-00.png`, `./output/0-05.png`, etc.

### Passo 4: Verificar
Abrir a pasta `output/` e confirmar que as imagens estão como esperado.

## Backends disponíveis

| Comando | Backend | Preço/img |
|---|---|---|
| `--backend together` (default) | Together AI | $0.0027 |
| `--backend replicate` | Replicate | $0.003 |
| `--backend bfl` | Black Forest Labs | $0.014 |
| `--backend openai` | OpenAI DALL-E 3 | $0.04-0.08 |

## Comandos rápidos

```bash
# Gerar com o backend default (Together AI)
python youtube-image-gen/generate_images.py prompts.json

# Gerar com outro backend
python youtube-image-gen/generate_images.py prompts.json --backend replicate

# Gerar em paralelo (mais rápido, cuidado com rate limits)
python youtube-image-gen/generate_images.py prompts.json --parallel 5
```

## Problemas conhecidos

- **Rate limit Together**: reduzir `--parallel` para 1 ou 2
- **Erro de encoding Unicode no Windows**: já corrigido (trocados símbolos por ASCII)
- **Modelo não encontrado**: verificar nome do modelo no script (Together mudou de `FLUX.1-schnell-Free` para `FLUX.1-schnell`)
