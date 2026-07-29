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
| `input_file` | Caminho para o arquivo `.txt` com os códigos ZPL. | (Obrigatório, exceto com `--zip`) |
| `--dpmm` | Densidade da impressora em pontos por mm. | `8` |
| `--width` | Largura da etiqueta em polegadas. | `3.94` (100 mm) |
| `--height` | Altura da etiqueta em polegadas. | `5.91` (150 mm) |
| `--output` | Diretório de saída para os arquivos PDF. | `~/Downloads` |
| `--prefix` | Prefixo para o nome dos arquivos gerados. | `labels` |
| `--print` | Nome da impressora (CUPS, macOS/Linux) para imprimir os PDFs automaticamente após a conversão. | (Nenhum) |
| `--zip` | Arquivo `.zip` contendo o `.txt` com o ZPL (e, opcionalmente, PDFs `page*.pdf` já prontos). Substitui o `input_file`. | (Nenhum) |
| `--print-all` | Imprime também os `page*.pdf` que vêm dentro do `.zip`. Requer `--print`. | `false` |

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

4. **Direto do `.zip`** (aquele que o marketplace entrega com o `.txt` do ZPL dentro):
   ```bash
   python3 zpl_to_pdf.py --zip pedido.zip
   ```

5. **Do `.zip`, imprimindo tudo** (as etiquetas convertidas *e* os `page*.pdf` que já vêm prontos):
   ```bash
   python3 zpl_to_pdf.py --zip pedido.zip --print Zebra_ZD220 --print-all
   ```

## 📦 Modo ZIP

O `--zip` extrai o arquivo, converte todos os `.txt` com ZPL que encontrar e retira de dentro dele os `page*.pdf` já prontos. Dando tudo certo, o `.zip` e os arquivos extraídos são apagados.

A regra do que sobra é simples: **só é apagado o PDF que foi impresso.**

- **Sem `--print`**: ficam em `--output` tanto o PDF convertido quanto o `page*.pdf` que veio no `.zip`.
- **Com `--print`**: os PDFs convertidos são impressos e apagados. O `page*.pdf` do `.zip` só é impresso (e apagado) se você passar também `--print-all`; caso contrário ele fica em `--output`.

## 📐 Tamanho do papel

Tudo é feito para a mesma etiqueta de **100 × 150 mm**:

- As etiquetas são geradas em `3.94 × 5.91 pol` (= 100 × 150 mm), que é o que o script pede à API do Labelary. `^PW`/`^LL` no ZPL ainda têm prioridade quando existem.
- Todo job de impressão leva `-o media=Custom.100x150mm`, para o CUPS não cair no papel padrão da fila.
- O `page*.pdf` do `.zip` é uma folha A4 deitada, então vai rotacionado (`orientation-requested=4`) e reduzido (`fit-to-page`) para caber na etiqueta. As etiquetas ZPL já saem no tamanho certo e são impressas na vertical, sem redução.

Arquivos `.txt` extras dentro do `.zip` que não tenham ZPL (uma lista de produtos, os metadados `__MACOSX` do macOS) são ignorados com um aviso. Se algo falhar, o `.zip` é preservado para você tentar de novo.

## 📲 Atalho para macOS

Para facilitar o uso no dia a dia, existe um [Atalho (Shortcut)](https://www.icloud.com/shortcuts/8c12d8d356ee49d68ec75870b2830aa9) que roda o script automaticamente.

Recomenda-se adicioná-lo à **barra de tarefas/Dock** — assim basta arrastar o arquivo `.zpl` sobre o ícone do atalho para converter (e imprimir, se configurado) sem precisar abrir o terminal.

## ⚙️ Como funciona

O script lê o arquivo de entrada, extrai os blocos de etiquetas delimitados por `^XA` e `^XZ`, e os envia para a API pública do **Labelary**. Ele também trata definições de gráficos (como comandos `~DG`) que possam estar presentes antes de cada etiqueta, garantindo que o PDF seja renderizado corretamente com todas as imagens e fontes necessárias.

---

Desenvolvido para facilitar a visualização e impressão de etiquetas térmicas sem a necessidade de uma impressora Zebra conectada.
