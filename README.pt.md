# ZPL to PDF Converter

[🇺🇸 English](README.md) | 🇧🇷 Português

Ferramenta em Python para converter etiquetas em formato **ZPL (Zebra Programming Language)** em documentos **PDF**, utilizando a API do [Labelary](https://labelary.com/).

## Funcionalidades

- **Conversão Automática**: Transforma arquivos `.txt` contendo códigos ZPL em PDFs prontos para impressão.
- **Divisão Inteligente**: Gera arquivos PDF com no máximo 16 etiquetas cada (configurável no código) para melhor organização.
- **Detecção de Tamanho**: Tenta detectar automaticamente a largura e altura da etiqueta a partir dos comandos `^PW` e `^LL` presentes no ZPL.
- **Suporte a Densidade (DPMM)**: Permite configurar a densidade da impressora (8 dpmm, 12 dpmm, etc.).
- **Organização de Arquivos**: Salva os PDFs no diretório de Downloads por padrão, com data e hora no nome do arquivo para evitar conflitos.

## Pré-requisitos

Antes de começar, você precisará ter o **Python 3** instalado em sua máquina e a biblioteca `requests`.
Testado com: Python **3.13.2** e requests **2.32.5**

### Instalação das dependências

Você pode instalar as dependências necessárias via pip:

```bash
pip install requests
```

Ou, se estiver usando um ambiente virtual:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip3 install requests
```

## Como Usar

Para converter um arquivo, basta executar o script passando o caminho do arquivo `.txt` como argumento:

```bash
python3 zpl_to_pdf.py etiquetas.txt
```

### Opções de Linha de Comando

O script suporta diversas opções para customizar a saída:

| Opção | Descrição | Padrão |
| :--- | :--- | :--- |
| `input_file` | Caminho para o arquivo `.txt` com os códigos ZPL. | (Obrigatório) |
| `--dpmm` | Densidade da impressora em pontos por mm. | `8` |
| `--width` | Largura da etiqueta em polegadas (ex: 4.0). | `4.0` |
| `--height` | Altura da etiqueta em polegadas (ex: 6.0). | `6.0` |
| `--output` | Diretório de saída para os arquivos PDF. | `~/Downloads` |
| `--prefix` | Prefixo para o nome dos arquivos gerados. | `labels` |
| `--print` | Nome da impressora (CUPS, macOS/Linux) para imprimir os PDFs automaticamente após a conversão. | (Nenhum) |

### Exemplos

1. **Conversão Simples**:
   ```bash
   python3 zpl_to_pdf.py minhas_etiquetas.txt
   ```

2. **Definindo tamanho e densidade específicos**:
   ```bash
   python3 zpl_to_pdf.py zpl.txt --width 4 --height 2 --dpmm 12
   ```

3. **Salvando em uma pasta específica**:
   ```bash
   python3 zpl_to_pdf.py zpl.txt --output ./etiquetas_finalizadas --prefix pedido_123
   ```

## 📲 Atalho para macOS

Para facilitar o uso no dia a dia, existe um [Atalho (Shortcut)](https://www.icloud.com/shortcuts/8c12d8d356ee49d68ec75870b2830aa9) que roda o script automaticamente.

Recomenda-se adicioná-lo à **barra de tarefas/Dock** — assim basta arrastar o arquivo `.zpl` sobre o ícone do atalho para converter (e imprimir, se configurado) sem precisar abrir o terminal.

## ⚙️ Como funciona

O script lê o arquivo de entrada, extrai os blocos de etiquetas delimitados por `^XA` e `^XZ`, e os envia para a API pública do **Labelary**. Ele também trata definições de gráficos (como comandos `~DG`) que possam estar presentes antes de cada etiqueta, garantindo que o PDF seja renderizado corretamente com todas as imagens e fontes necessárias.

---

Desenvolvido para facilitar a visualização e impressão de etiquetas térmicas sem a necessidade de uma impressora Zebra conectada.
