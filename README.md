# LLM Code Smells Detector (Artifact)

This repository contains the source code and dataset for the empirical study:
**"Identification and Empirical Analysis of Code Smells in LLM-based Applications"**

## Contents
*   `research_scanner.py`: The custom AST-based static analysis tool developed in Python to detect three specific LLM smells (Hardcoded Prompts, Missing Error Handling, Missing Cost Limits).
*   `final_dataset_50.json`: The raw output of the scanner, containing 51,585 detected smell instances across 50 open-source Python repositories.
*   `bar_chart_smells.png` & `pie_chart_smells.png`: The generated charts for the paper's results section.
   
> **Note:** The `research_scanner.py` file is the actual implementation of **Algorithm 1** presented in the paper. While the core logical steps are identical, this Python script includes additional file-handling and error-handling mechanisms (e.g., using `ast.NodeVisitor` and `try-except` blocks for file I/O) to ensure robustness.

## How to Run the Tool
1. Clone the repository or download the files.
2. Ensure you have Python 3.x installed.
3. Run the scanner on your target directory:
   ```bash
   python research_scanner.py /path/to/your/python/repository --out results.json
