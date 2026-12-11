<div align="center">

# FonteConverte

**Transforme imagens de letras desenhadas à mão em uma fonte de verdade.**

Importe uma foto do seu alfabeto, desenhe com o mouse ou traga imagens de letras
soltas — o FonteConverte detecta, vetoriza e monta um arquivo **TTF / OTF / WOFF**
pronto para usar no Word, Canva, Photoshop ou onde você quiser.

Interface em PySide6 com visual escuro no estilo VS Code.

*Desenvolvido por Matheus Araújo.*

</div>

---

## ✨ Recursos

- **Três formas de começar**
  - 📷 **Uma foto do alfabeto** — a imagem é detectada e fatiada automaticamente em glifos.
  - ✏️ **Desenhar** — desenhe cada letra com o mouse sobre linhas-guia (base, altura-x, capitular, ascendente/descendente).
  - 🖼️ **Imagens individuais** — uma letra por arquivo (nomeie como `A.png`, `b.png`, `1.png`…).
- **Detecção inteligente** — binarização Otsu, remoção de fundo/moldura e de linhas de grade, agrupamento de pingos de `i`/`j` e acentos, e padronização automática de altura por linha (maiúsculas, minúsculas e dígitos saem no tamanho certo).
- **Correção individual** — errou só uma letra na detecção automática? Abra "Corrigir seleção", ajuste apenas o retângulo problemático e mantenha o resto.
- **Marcação manual** — para imagens que não detectam bem, marque cada letra com um retângulo; o app captura e avança sozinho.
- **Bordas lisas** — a vetorização suaviza as ondulações do traço, deixando o contorno limpo e definido mesmo em imagens de baixa resolução.
- **Editor com prévia ao vivo** — grade de glifos, ajuste de espaçamento, reaproveitamento de maiúsculas/minúsculas e geração de acentuadas a partir das letras base.
- **Nome personalizado** — defina como a fonte aparece na lista dos programas.
- **Exportação sem travar** — gera TTF, OTF e WOFF em segundo plano, com cache para ser instantânea.

## 🚀 Como usar

1. **Tela inicial** — escolha como começar (foto, desenho ou imagens soltas). Você também pode arrastar e soltar arquivos na janela, ou experimentar com a fonte de demonstração.
2. **Confira suas letras** — ao importar uma foto, o app mostra os glifos agrupados por linha. Digite os caracteres de cada linha (sem espaços) ou use o preenchimento automático **A–Z / a–z / 0–9**. Se algo ficou errado, use **Corrigir seleção (uma letra)** ou **Marcar do zero**.
3. **Editor** — revise a grade de glifos, veja a prévia ao vivo, ajuste espaçamento e dê um nome à fonte.
4. **Exportar** — baixe sua fonte em **TTF** (recomendado), **OTF** ou **WOFF**.

> 💡 **Instalando a fonte no Windows:** depois de exportar, clique com o botão direito no arquivo e escolha *Instalar*. Se estiver atualizando uma fonte que já instalou, desinstale a versão antiga primeiro (Configurações → Fontes) e feche os programas abertos — ou dê um nome diferente — para evitar conflito com o cache do sistema.

## 🧩 Pipeline técnico

A conversão acontece em três etapas, no pacote [`app/core/`](app/core/):

| Etapa | Arquivo | O que faz |
|-------|---------|-----------|
| **Segmentação** | [`segment.py`](app/core/segment.py) | Binarização Otsu, detecção de polaridade, remoção de fundo/moldura e linhas de grade, detecção de linhas por projeção, componentes conectados (SciPy), agrupamento de pingos/acentos e padronização de altura/base por linha. |
| **Vetorização** | [`trace.py`](app/core/trace.py) | Converte o bitmap em contornos Bézier com `potrace` (potracer). Faz upscale com anti-aliasing + desfoque + mediana para suavizar as bordas, com cache por conteúdo do bitmap. |
| **Construção da fonte** | [`fontbuild.py`](app/core/fontbuild.py) | Monta a fonte com `fontTools` (glyf/CFF, cubic→quadratic para TTF), cmap com *fallback* de caixa/acento e tabelas `name`/`OS/2`/`hmtx` compatíveis com o Word. |

As métricas usam UPM 1000, cap-height 700, x-height 500, ascender 800 e descender -200. Letras importadas de foto recebem escala e linha de base padronizadas por linha; letras desenhadas usam a posição exata sobre as guias; as demais caem numa heurística por classe de caractere.

## 📁 Estrutura do projeto

```
FonteConverte/
├─ run.py                  # ponto de entrada
├─ app/
│  ├─ main.py              # inicializa QApplication e a janela
│  ├─ theme.py             # tema escuro (QSS)
│  ├─ core/                # pipeline (sem dependência da interface)
│  │  ├─ segment.py        # segmentação da imagem em glifos
│  │  ├─ trace.py          # vetorização (potrace) + suavização
│  │  ├─ fontbuild.py      # montagem TTF/OTF/WOFF (fontTools)
│  │  ├─ model.py          # Glyph, FontMetrics, FontProject
│  │  └─ charset.py        # conjuntos de caracteres e ordem padrão
│  └─ ui/                  # interface (PySide6)
│     ├─ main_window.py    # orquestra os fluxos
│     ├─ start_view.py     # tela inicial
│     ├─ detect_dialog.py  # "Confira suas letras"
│     ├─ manual_select.py  # marcação/correção manual
│     ├─ draw_canvas.py    # desenho com o mouse
│     ├─ editor_view.py    # editor, prévia e exportação
│     └─ adjust_dialog.py  # ajuste de altura/base por glifo
└─ build/
   └─ build.py             # PyInstaller + Inno Setup
```

## 🛠️ Rodar em desenvolvimento

Requer **Python 3.10+**.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux/macOS
pip install -r requirements.txt
python run.py
```

Dependências principais: PySide6, numpy, Pillow, scipy, potracer e fonttools.

## 📦 Compilar executável e instalador (Windows)

Requer **PyInstaller** (`pip install pyinstaller`) e **Inno Setup 6** instalados.

```bash
python build/build.py              # apenas o executável
python build/build.py --installer  # executável + instalador
```

- Executável: `dist/FonteConverte/FonteConverte.exe`
- Instalador: `installer/FonteConverte-Setup-1.0.0.exe`

## 📄 Licença

As fontes geradas pertencem a quem as cria. O aplicativo foi desenvolvido por **Matheus Araújo**.
