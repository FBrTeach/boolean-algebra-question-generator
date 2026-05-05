# Boolean Algebra Question Generator

A desktop application that generates randomised **OCR H446 A-Level Computer Science** practice papers as PDFs, covering the Boolean algebra and logic topics from the specification.

Each run produces two PDFs — a question paper and a full answer sheet — both seeded for reproducibility.

---

## Topics covered

| Topic | Easy | Medium | Hard |
|---|---|---|---|
| **Truth Tables** | 2 variables, no intermediate columns | 3 variables, 2 intermediate columns | 4 variables, 3 intermediate columns |
| **Boolean Algebra** | Single-step simplifications | Multi-step simplifications | Complex multi-step simplifications |
| **Karnaugh Maps** | 2-variable maps | 3-variable maps | 4-variable maps |
| **Logic Gates** | Simple 2-input circuits | Multi-gate circuits | Deep nested circuits |
| **D-Type Flip-Flops** | 3–4 clock cycles | 5–6 clock cycles | 7–8 clock cycles |

---

## Requirements

- Python 3.10 or later
- The packages listed in `requirements.txt`

> **Note:** `matplotlib` is also required (used internally for rendering logic gate diagrams). It is pulled in automatically as a dependency of `schemdraw`.

---

## Installation

1. Clone the repository:
   ```
   git clone https://github.com/FBrTeach/boolean-algebra-question-generator.git
   cd boolean-algebra-question-generator
   ```

2. Create and activate a virtual environment (recommended):
   ```
   python -m venv .venv

   # Windows
   .venv\Scripts\activate

   # macOS / Linux
   source .venv/bin/activate
   ```

3. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

---

## Running the application

```
python gui/app.py
```

This opens the GUI. You do not need to run any other scripts.

---

## Using the GUI

![GUI screenshot](docs/gui_screenshot.png)

### 1 — Set question counts

The grid lets you choose how many questions to generate for each **topic** (rows) and **difficulty** (columns). Set any cell to `0` to skip that combination entirely.

### 2 — Set the seed

The seed controls the random number generator. The same seed always produces the same questions, so you can hand the same paper to multiple classes or regenerate it later.

### 3 — Choose an output folder

Click **Browse…** to select where the PDFs will be saved. The folder must already exist.

### 4 — Generate

Click **Generate PDFs**. Two files are written to the output folder:

| File | Contents |
|---|---|
| `questions.pdf` | Question paper with blank answer spaces |
| `answers.pdf` | Full worked answers / completed diagrams |

The seed number is printed in the title of both PDFs so papers can always be matched to their answers.

> **Tip:** Your settings (question counts, seed, output folder) are saved automatically when you close the application and restored next time you open it.

---

## Output examples

### Boolean Algebra
Students are shown an unsimplified expression and must state each simplification step with the law used.

![Boolean Algebra example](docs/example_boolean_algebra.png)

### Truth Tables
Students complete the output column (and any intermediate columns) for all input combinations.

![Truth Table example](docs/example_truth_table.png)

### Karnaugh Maps
Students identify and circle the largest valid groups and write the simplified expression for the circuit.

![Karnaugh Map example](docs/example_kmap.png)

### Logic Gates
Either given a Boolean expression to draw as a circuit, or shown a circuit diagram and asked to write the expression.

![Logic Gates example 1](docs/example_logic_gates_1.png)
![Logic Gates example 2](docs/example_logic_gates_2.png)

### D-Type Flip-Flops
Students are shown CLK and D waveforms on a timing diagram and must draw the Q output.

![D-Type Flip-Flop example](docs/example_d-type_flip-flop.png)

---

## Project structure

```
.
├── expressions/        # AST node types, evaluator, formatter
├── generators/         # Question generation logic (one module per topic)
├── rendering/          # ReportLab flowable renderers (one module per topic)
├── output/             # PDF assembly (pdf_builder.py)
├── gui/                # tkinter GUI (app.py)
└── requirements.txt
```
