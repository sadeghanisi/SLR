# Complete User Guide
# Universal Systematic Literature Review (SLR) Assistant

**For Students, Researchers, and Professors — No Technical Background Required**

### Setting up evidence checks

In the Web App processing settings or the desktop extraction fields tab, enter one field per line. A plain field name still works. To limit where a value can come from, supply four parts separated by vertical bars.

```text
sample_size | number | methods | Participants enrolled at baseline
accuracy | percent | abstract | Absolute test accuracy of the proposed method
method_family | family | full | Proposed family name without a variant suffix
tested_version | version | results | Final version evaluated in the main comparison
```

Available types are `text`, `number`, `percent`, `boolean`, `family` and `version`. Sections are `full`, `byline`, `abstract`, `body`, `introduction`, `methods`, `results`, `discussion` and `conclusion`. Use the full paper when it has no recognizable headings. A missing or ambiguous section leaves the field unresolved. For an existing extraction prompt, a line such as `rate = percentage of responses in the abstract only, digits without the unit` supplies a definition for a matching field. Structured specifications are preferable for explicit control.

For an independent check, enter a **Second reviewer model ID** under processing settings or the desktop advanced model settings. Choose a different model supported by the same provider and endpoint. The reviewer receives selected passages, definitions and review instructions using the same credentials. It can check document eligibility, choose a better passage or identify an unresolved field. A selected passage still has to match the paper and pass the source checks. A failed adjudication leaves the disputed result for human review. Leave the ID empty to skip the independent model. Field retries use the current settings and keep the original structured field specification when available.

**Adapt reasoning** is optional. With Custom OpenAI-Compatible endpoints supporting `qwen3.8-flash` or `deepseek-v4.1-flash`, routine PDF requests disable extended reasoning. Evidence checks request medium effort and difficult cases request high effort. If an extended reasoning request returns an empty answer and retries are enabled, the app repeats that check once with extended reasoning off. The same source checks apply. Other models use provider defaults. The audit ledger records requested review effort, model, request hash, outcome and token usage when available. Both options can add cost. Reviewers still make final decisions.

### Reviewing evidence and incomplete results

Screening shows a source excerpt when the proposed wording can be located. A warning means the excerpt could not be verified. Check the paper before accepting a suggestion. Even an exact text match can be irrelevant to the eligibility rule.

An extraction marked **partial** retains the verified fields. Check the error column for unresolved fields. A blank unresolved field needs review. “Not reported” is the model's assessment of the supplied excerpt. Counts of complete extractions exclude partial rows. An included paper can have a failed extraction.

In the Web App, open **Results → Workspace Review Queue → Review extracted fields**. Check the page, surrounding text and section when available. The page is the PDF page number, counting the first page as 1. The offset counts characters from the start of the converted document after any skipped pages. Within the requested section a quote must identify a unique source span. Passage IDs refer to that version of the converted text. When a paper spans multiple windows, the screening export keeps the individual decisions and verified excerpts. Check the full paper whenever windows disagree.

- **Approve original** accepts a pending value. **Save correction** requires a source note. A correction does not inherit the original quotation.
- **Reject** leaves the approved value blank. **Retry field** reads that PDF again using the currently selected provider and model. Enter the precise field definition in the note before retrying. The new proposal requires review.
- **History** shows revisions for the current suggestion. Processing a PDF again starts a fresh set of proposals. Previous revisions stay in the workspace database. Export current decisions before reprocessing.
- **Workspace Exports** includes a field CSV when available. Filter by human screening status and use the approved value column. The processing spreadsheets retain the original AI output.
- After deduplication, open **Review preprint and publication links**. Compare author lists and publication details. Confirm or dismiss suggested links. The link CSV records this choice. Record and PDF counts continue to count separate reports.

The workspace stores evidence excerpts and field revisions locally even when full-text retention is off. Back up closed workspaces before opening them with a newer release. Prior exports are unchanged. Field review applies to new runs.

For author order, link the PDF to a citation before processing. The converter uses page geometry for recognizable multi-column headers. First-author checks use family names from citations in surname-first format. Check complex layouts against the PDF.

---

## Table of Contents

1. [What Is This Tool and Why Should I Use It?](#1-what-is-this-tool-and-why-should-i-use-it)
2. [Understanding the Key Concepts (Plain Language)](#2-understanding-the-key-concepts-plain-language)
3. [What You Will Need Before Starting](#3-what-you-will-need-before-starting)
4. [Installing Python (Step-by-Step for Beginners)](#4-installing-python-step-by-step-for-beginners)
5. [Installing the Tool](#5-installing-the-tool)
6. [Choosing and Setting Up an AI Provider](#6-choosing-and-setting-up-an-ai-provider)
7. [Launching the Application](#7-launching-the-application)
8. [Understanding the Application Window](#8-understanding-the-application-window)
9. [Workflow A — Screening from a Reference List (Recommended First Step)](#9-workflow-a--screening-from-a-reference-list-recommended-first-step)
10. [Workflow B — Processing Full-Text PDF Papers](#10-workflow-b--processing-full-text-pdf-papers)
11. [Customizing Your Research Criteria](#11-customizing-your-research-criteria)
12. [Advanced Settings Explained](#12-advanced-settings-explained)
13. [Understanding Your Results](#13-understanding-your-results)
14. [Cost Guide — Free and Paid Options](#14-cost-guide--free-and-paid-options)
15. [Troubleshooting Common Problems](#15-troubleshooting-common-problems)
16. [Frequently Asked Questions](#16-frequently-asked-questions)
17. [Best Practices for Researchers](#17-best-practices-for-researchers)
18. [Keyboard Shortcuts](#18-keyboard-shortcuts)
19. [Glossary of Terms](#19-glossary-of-terms)
20. [Web Application — Browser-Based Interface](#20-web-application--browser-based-interface)

---

## 1. What Is This Tool and Why Should I Use It?

### What Is a Systematic Literature Review?

A **Systematic Literature Review (SLR)** is a rigorous, structured method of reviewing all published research on a specific topic. Unlike a regular literature review where you pick papers you already know, a systematic review follows a strict protocol:

1. You define exact **inclusion** and **exclusion criteria** (rules for which papers count).
2. You search multiple academic databases (PubMed, Scopus, Web of Science, etc.).
3. You screen **every** result — sometimes thousands of papers — against your criteria.
4. You extract specific information from the papers that qualify.
5. You report your findings transparently so other researchers can replicate your process.

This process is considered the **gold standard** in research because it is unbiased and reproducible. However, it is also extremely time-consuming. Screening 5,000 papers manually can take months.

### What Does This Tool Do?

This tool uses **Artificial Intelligence** to assist with the most time-consuming steps:

- **Screening**: It reads each paper and suggests whether it appears to meet your inclusion criteria.
- **Data Extraction**: It creates a first draft of the specific information you need (study design, sample size, outcomes, etc.).
- **Deduplication**: It removes duplicate papers that came from different databases.
- **Export**: It generates clean Excel and CSV files for review, plus Workspace Mode reporting exports with PRISMA-ready counts and methods disclosure text.
- **Workspace Mode**: In the Web App, it can save references, PDF metadata, AI suggestions, human decisions, and audit events inside a local project folder.

**You remain in control.** The AI assists you; it does not replace your academic judgment. In Workspace mode, an AI include/exclude result is only a suggestion. Final Include, Exclude, or Maybe status requires a human decision.

### Who Is This Tool For?

- **Students** conducting a systematic review as part of a thesis or dissertation.
- **Researchers** managing large literature screening projects.
- **Professors** supervising students or leading multi-paper research projects.
- **Anyone** who needs to process many research papers systematically.

**You do NOT need any programming or computer science knowledge to use this tool.**

---

## 2. Understanding the Key Concepts (Plain Language)

Before diving in, here are simple explanations of technical terms you will encounter.

### What Is Artificial Intelligence (AI)?

Artificial Intelligence refers to computer programs that can perform tasks that normally require human intelligence — reading text, understanding language, making decisions, and summarizing information. In this tool, AI reads your papers and decides whether they match your research topic.

### What Is a Large Language Model (LLM)?

A **Large Language Model** (LLM) is a specific type of AI that has been trained on billions of pages of text (books, scientific articles, websites) and learned to understand and generate human language at an expert level.

Think of it like this: you have a very knowledgeable research assistant who has read essentially everything ever published, can read a new paper in seconds, and can answer questions like "Does this paper study the effect of air pollution on children's asthma in a randomized controlled trial?"

Examples of LLMs:
- **GPT-4o** (made by OpenAI, the company behind ChatGPT)
- **Claude** (made by Anthropic)
- **Gemini** (made by Google)
- **DeepSeek** (a Chinese company offering very affordable options)
- **Llama** (a model you can run on your own computer for free)

### What Is an API?

An **API** (Application Programming Interface) is a way for one software program to talk to another. When this tool sends a paper to an AI for screening, it does so through an API — it's like a postal system that sends your paper to the AI company's servers and receives the screening decision back.

Most AI companies charge a small fee for each piece of text you send them. This fee is measured in "tokens" (roughly, every 4 characters of text equals 1 token).

### What Is an API Key?

An **API Key** is like a password or ID card that tells the AI company "this request is coming from my account." When you sign up with an AI provider (OpenAI, Anthropic, etc.), they give you a unique key. You paste this key into the tool so it can access the AI on your behalf.

**Keep your API key private** — treat it like a password. Anyone with your key can use your account and spend your credits.

### What Is a Model?

Different AI providers offer several versions of their AI, called **models**. Larger, more powerful models are more expensive but make better decisions. Smaller models are cheaper and faster.

For example, OpenAI model choices may include:
- **gpt-5.5** — quality-focused default
- **gpt-5.4-mini** — balanced cost and quality
- **gpt-5.4-nano** — lower-cost option

You choose the model inside the tool. You can also type any model ID manually, including newly released IDs that are not yet in the built-in recommendation list.

### What Is PRISMA?

**PRISMA** (Preferred Reporting Items for Systematic Reviews and Meta-Analyses) is an international standard for reporting systematic reviews. It defines a flow diagram showing how many papers you found, removed as duplicates, screened, and included. This tool supports PRISMA-aligned workflows and can generate PRISMA-ready counts from workspace data, but you remain responsible for checking those counts and for final PRISMA reporting and methodological integrity.

---

## 3. What You Will Need Before Starting

### Hardware Requirements

| Requirement | Minimum | Recommended |
|---|---|---|
| Operating System | Windows 10, macOS 10.14, Linux | Windows 11, macOS 14+ |
| RAM (computer memory) | 4 GB | 8 GB or more |
| Disk Space | 2 GB free | 5 GB free |
| Internet Connection | Required (for cloud AI) | Stable broadband |

> **Note:** If you choose the free local AI option (Ollama), you need at least 8 GB of RAM and 10 GB of free disk space. More details in Section 6.

### Software Requirements

- **Python 3.8 or newer** — a free programming language. You will install it in Section 4.
- **This tool's files** — which you already have.

### Research Materials

You will need either or both of the following:
- **Reference files** exported from academic databases (PubMed, Scopus, Web of Science) in `.ris`, `.bib`, or `.csv` format.
- **PDF files** of full-text papers you want to process.

### Account with an AI Provider (Optional — Free Options Available)

You need access to an AI service. If you want a completely **free** option, you can use Ollama (runs on your own computer). Details in Section 6.

---

## 4. Installing Python (Step-by-Step for Beginners)

Python is the programming language this tool is written in. You need to install it once, and then it runs in the background — you will never need to write any code yourself.

### Step 1: Check if Python is Already Installed

1. Press the **Windows key + R** on your keyboard.
2. Type `cmd` and press Enter. A black window (called the Command Prompt) will open.
3. Type the following and press Enter:
   ```
   python --version
   ```
4. If you see something like `Python 3.10.11`, Python is already installed. Skip to Section 5.
5. If you see an error or a version starting with `2.`, continue below.

### Step 2: Download Python

1. Open your web browser and go to: **https://www.python.org/downloads/**
2. Click the large yellow button that says **"Download Python 3.xx.x"** (the exact version number does not matter as long as it starts with 3).
3. The download will start automatically. Wait for it to finish.

### Step 3: Install Python

1. Open the downloaded file (it will be named something like `python-3.12.0-amd64.exe`).
2. **IMPORTANT**: Before clicking Install, check the box at the bottom that says **"Add Python to PATH"**. This step is critical.
3. Click **"Install Now"**.
4. Wait for the installation to complete (about 2 minutes).
5. Click **"Close"**.

### Step 4: Verify the Installation

1. Close and reopen the Command Prompt (press Windows + R, type `cmd`, press Enter).
2. Type:
   ```
   python --version
   ```
3. You should now see `Python 3.x.x`. Installation is complete.

---

## 5. Installing the Tool

### Method A: Automatic Installation (Recommended for Windows)

This is the easiest method. You only need to click a file.

1. Find the file called **`install_dependencies.bat`** in the tool's folder.
2. **Double-click** it.
3. A black window will open and you will see text scrolling as packages are downloaded and installed.
4. Wait until you see "All dependencies installed successfully" or the window closes on its own.
5. Done! You can now launch the tool.

### Method B: Manual Installation

If Method A does not work on your computer:

1. Open the Command Prompt (Windows + R, type `cmd`, Enter).
2. Navigate to the tool's folder. For example, if the tool is on your Desktop in a folder called "systematic", type:
   ```
   cd Desktop\systematic
   ```
   (Replace the path with wherever you saved the tool.)
3. Type the following command and press Enter:
   ```
   pip install -r requirements.txt
   ```
4. Wait for all packages to download and install. This may take 3–5 minutes.
5. When you see the cursor return to a normal prompt, installation is complete.

### What Was Just Installed?

The tool requires several supporting software packages:
- **PDF readers** — to extract text from PDF files
- **Data handlers** — to create Excel and CSV output files
- **AI connectors** — to communicate with AI providers
- **Interface components** — to display the graphical window

---

## 6. Choosing and Setting Up an AI Provider

This is the most important decision before using the tool. You need access to an AI provider to screen papers with AI assistance. Providers are labelled by privacy level:

- `local_only`: paper text stays on your computer or local network endpoint.
- `direct_cloud`: paper text is sent directly to the selected cloud provider.
- `router_third_party`: paper text goes through an additional router provider before reaching the final model provider.
- `custom_endpoint`: you provide the endpoint, so privacy depends on where that endpoint is hosted.

Router providers such as OpenRouter send paper text through an additional third party before it reaches the selected model provider. For maximum privacy, use Ollama or another local model endpoint you control.

The built-in model lists are recommendations, not restrictions. You can manually type any valid model ID supported by your provider, including models released after this guide was written.

---

### Option 1: Ollama — Completely FREE, Runs on Your Computer

**Best for:** Researchers with large projects who want to avoid any costs, or those with privacy concerns about sending paper content to external servers.

**Requirement:** A computer with at least 8 GB of RAM.

**How it works:** Ollama downloads an AI model (a large file, typically 4–8 GB) and runs it entirely on your own computer. No data ever leaves your machine. No internet needed after setup.

#### Setting Up Ollama

**Step 1: Download Ollama**
1. Go to: **https://ollama.com/download**
2. Click "Download for Windows" (or macOS/Linux as appropriate).
3. Run the installer and follow the prompts.

**Step 2: Download an AI Model**
1. Open the Command Prompt.
2. Type the following and press Enter:
   ```
   ollama pull llama3.2
   ```
   This downloads a capable, free AI model (~2.0 GB). Wait for it to complete.
3. Alternatively, for a stronger model (requires more RAM):
   ```
   ollama pull mistral
   ```

**Step 3: Start the Ollama Service**
1. In the Command Prompt, type:
   ```
   ollama serve
   ```
2. Leave this window open while you use the tool. Ollama must be running in the background.

**Step 4: In the Tool**
- Set **Provider** to: `Ollama (Local)`
- **API Key**: Leave blank (not required)
- **Model**: Type `llama3.2` (or whichever model you downloaded)
- **Base URL**: `http://localhost:11434`

---

### Option 2: DeepSeek — Cloud Provider

**Best for:** Researchers who want a cloud AI option and have checked that its current privacy and pricing terms fit their project.

**Cost:** Provider pricing changes frequently. Check the current DeepSeek pricing page before running a large batch.

#### Setting Up DeepSeek

1. Go to: **https://platform.deepseek.com**
2. Click **"Sign Up"** and create a free account using your email.
3. After signing in, click your profile picture (top right) → **"API Keys"**.
4. Click **"Create new API key"**, give it a name (e.g., "SLR Project"), and click **Create**.
5. **Copy the key** (it starts with `sk-`). Store it somewhere safe — you can only view it once.

**In the Tool:**
- Set **Provider** to: `DeepSeek`
- **API Key**: Paste your key
- **Model**: `deepseek-chat`

---

### Option 3: OpenAI — Direct Cloud Provider

**Best for:** Researchers who want a direct cloud provider and have checked that OpenAI's current data and pricing terms fit their project.

**Cost:** Pricing and available models change frequently. Check OpenAI's current pricing page before large runs.

#### Setting Up OpenAI

1. Go to: **https://platform.openai.com**
2. Click **"Sign Up"** if you are new, or **"Log In"** if you already have a ChatGPT account (they share the same login).
3. After logging in, click your profile (top right) → **"API keys"** in the left sidebar.
4. Click **"+ Create new secret key"**.
5. Give it a name, click **"Create secret key"**.
6. **Copy the key immediately.** It starts with `sk-` and you cannot view it again.
7. You may need to add a payment method: go to **"Billing"** → **"Add payment method"**. A $5 credit is a good starting point for testing.

**In the Tool:**
- Set **Provider** to: `OpenAI`
- **API Key**: Paste your key
- **Model**: choose a recommended model such as `gpt-5.5`, `gpt-5.4-mini`, or manually type any valid OpenAI model ID

---

### Option 4: Anthropic Claude — Excellent for Scientific Text

**Best for:** Researchers who find Claude's reasoning particularly well-suited for academic papers.

**Cost:** Check Anthropic's current pricing page before large runs.

#### Setting Up Anthropic Claude

1. Go to: **https://console.anthropic.com**
2. Click **"Sign Up"** and create an account.
3. After logging in, go to **"API Keys"** in the left sidebar.
4. Click **"Create Key"**, name it, and copy it (starts with `sk-ant-`).
5. Add a payment method if needed under **"Billing"**.

**In the Tool:**
- Set **Provider** to: `Anthropic (Claude)`
- **API Key**: Paste your key
- **Model**: choose a recommended Claude model or manually type any valid Anthropic model ID

---

### Option 5: Google Gemini — Strong Alternative

**Best for:** Researchers already using Google services, or those wanting a strong free-tier option.

**Cost:** Check Google's current Gemini API pricing and free-tier limits before large runs.

#### Setting Up Google Gemini

1. Go to: **https://aistudio.google.com**
2. Sign in with your Google account.
3. Click **"Get API Key"** → **"Create API key"**.
4. Copy the key.

**In the Tool:**
- Set **Provider** to: `Google Gemini`
- **API Key**: Paste your key
- **Model**: choose a stable Gemini model ID when reproducibility matters, or manually type any valid Gemini model ID

---

### Option 6: Mistral AI — European Provider

**Best for:** Researchers requiring EU data compliance (GDPR).

#### Setting Up Mistral

1. Go to: **https://console.mistral.ai**
2. Sign up and create an account.
3. Navigate to **"API Keys"** and create one.

**In the Tool:**
- Set **Provider** to: `Mistral`
- **API Key**: Paste your key
- **Model**: choose a recommended Mistral model or manually type any valid Mistral model ID

---

### Which Provider Should I Choose?

| Your Situation | Recommended Option |
|---|---|
| I have no budget at all | Ollama (free, local) |
| I want a budget-conscious cloud option | Compare current DeepSeek, Gemini, and other provider pricing |
| I want a direct cloud provider | OpenAI, Anthropic, Gemini, DeepSeek, Mistral, Kimi, or Grok |
| I want an EU-based provider option | Review current Mistral terms |
| I already have a Google account | Google Gemini |
| I want to compare several clouds through one account | OpenRouter, with the added router third party clearly considered |

---

## 7. Launching the Application

### On Windows (Easiest Method)

1. Find the file called **`launch_gui.bat`** in the tool's folder.
2. **Double-click** it.
3. The application window will open within a few seconds.

### Alternative Method (All Operating Systems)

1. Open the Command Prompt (Windows) or Terminal (macOS/Linux).
2. Navigate to the tool's folder:
   ```
   cd path\to\systematic
   ```
   (Replace `path\to\systematic` with the actual location, e.g., `cd Desktop\systematic`)
3. Type and press Enter:
   ```
   python slr_gui.py
   ```
4. The application window will open.

### If the Application Does Not Open

If you see an error about a missing module, go back to Section 5 and run the installation again. The most common cause is that the dependencies were not installed correctly.

---

## 8. Understanding the Application Window

When the application opens, you will see a window with a **blue header bar** at the top and **five tabs** below it.

### The Header Bar

At the very top of the window:
- **Left side**: The tool's name and version number.
- **Right side**: A connection indicator (⬤) that shows whether the AI is ready:
  - **Gray "Not tested"**: You have not tested the connection yet.
  - **Green**: Connected successfully.
  - **Red**: Connection failed — check your API key and internet.

At the very bottom of the window:
- A **status bar** that shows what the tool is currently doing and the current time.

### The Five Tabs

| Tab | Purpose |
|---|---|
| Ingestion | Import reference lists from databases, remove duplicates, screen titles and abstracts |
| Setup | Configure AI settings, select PDF folders, set screening criteria |
| Monitor | Watch processing in real time with progress bars and statistics |
| Results | Review and export your final results |
| Help | Built-in help and quick reference |

---

## 9. Workflow A — Screening from a Reference List (Recommended First Step)

This workflow is for **PRISMA Phase 2 and 3**: importing your search results from academic databases and screening titles and abstracts before downloading full PDFs.

**When to use this:** When you have just done your database searches and have hundreds or thousands of references to screen.

### Step 1: Export Your Search Results from Databases

In PubMed, Scopus, Web of Science, or any other database, save your search results as:
- `.ris` format (most universal — works with all databases)
- `.bib` format (common in computer science databases)
- `.csv` format (spreadsheet format)

**How to export from PubMed:**
1. Run your search in PubMed.
2. Click **"Save"** above the results list.
3. Under "Format", select **"PubMed"** or **"Citation"**.
4. Click **"Create file"**.

**How to export from Scopus:**
1. Run your search and select all results (checkbox at top).
2. Click **"Export"**.
3. Choose **"RIS format"**.
4. Make sure all metadata fields are checked.
5. Click **"Export"**.

**How to export from Web of Science:**
1. Select all results on the page.
2. Click **"Export"** → **"RIS Format"**.
3. Select "Record Content: Full Record".
4. Click **"Export"**.

### Step 2: Open the Ingestion Tab

Click the **Ingestion** tab at the top of the application window.

You will see a workflow banner explaining the steps, and below it several sections.

### Step 3: Load Your Reference File

In the **Reference File** section:

1. Click the **"Browse…"** button.
2. Navigate to where you saved your exported reference file.
3. Select the file and click **"Open"**.
4. The tool will display basic information about the file (number of records found, file size).

### Step 4: Parse the References

Click the **"Parse"** button (or similar — the exact label may read "Parse File").

The tool will read through your file and display how many references were found. Each reference includes the title, abstract, authors, year, and journal where available.

### Step 5: Deduplicate

If you searched multiple databases, the same paper may appear multiple times. Click **"Deduplicate"**.

The tool uses **fuzzy matching** (a technique that finds papers with very similar titles even if they are not letter-for-letter identical) to identify and remove duplicates. After deduplication, you will see a summary:
- Total records found
- Duplicates removed
- Unique records remaining

### Step 6: Set Up Your Screening Criteria

Before the AI can screen your abstracts, you need to tell it what to look for. Go to the **Screening Criteria** section within the Ingestion tab, or click **"Customize Screening & Extraction Criteria"** in the Setup tab.

See Section 11 of this guide for detailed instructions on writing screening criteria.

### Step 7: Configure Your AI (Before Screening)

The Ingestion tab uses the same AI settings you configure in the Setup tab. Before running screening, go to the **Setup** tab and:
1. Select your **Provider** from the dropdown menu.
2. Enter your **API Key**.
3. Select your **Model**.
4. Click **"Test Connection"** to confirm everything works.

### Step 8: Run Abstract Screening

Return to the **Ingestion** tab and click **"Screen Abstracts"** (the exact button label may vary).

The AI will:
1. Read each paper's title and abstract.
2. Compare it against your inclusion/exclusion criteria.
3. Assign one of four decisions to each paper:
   - **Include** — meets your criteria
   - **Exclude** — does not meet your criteria
   - **Flag for Review** — borderline case (you must decide)
   - **Error** — the abstract could not be read

You will see a progress bar as papers are processed. A table will fill in with decisions and the AI's reasoning.

### Step 9: Review and Override Decisions

After screening, go through the results table. For any paper where you disagree with the AI's decision:
1. Click on the paper in the table.
2. Look for an **"Override"** button or a dropdown to change the decision.
3. Select your preferred decision.

**This is an essential quality control step.** Always review flagged papers and a random sample of excluded papers to ensure the AI is working correctly.

### Step 10: Export Your Results

Click **"Export Included"** to save only the papers marked as "Include" to a CSV or Excel file. Use this list to then download the full-text PDFs for the next stage of your review.

---

## 10. Workflow B — Processing Full-Text PDF Papers

This workflow is for **PRISMA Phase 4**: detailed screening and data extraction from full-text PDF papers.

**When to use this:** After you have downloaded the PDFs for all papers that passed title/abstract screening.

### Step 1: Organize Your PDF Files

Create a folder on your computer and place all PDF files in it. Tips:
- Name each PDF clearly (e.g., `Smith_2022_RCT_diabetes.pdf`).
- Keep all PDFs in one folder by default. To process PDFs inside subfolders too, enable **Include subfolders** before starting.
- Make sure files are actual PDFs, not just renamed image files.

### Step 2: Open the Setup Tab

Click the **Setup** tab.

### Step 3: Configure Your AI Provider

In the **AI Provider Configuration** section:

1. **Provider**: Click the dropdown and select your AI service (e.g., "OpenAI", "Ollama (Local)", "DeepSeek").
2. **API Key**: Paste your API key into the field. Click the **"Show"** checkbox if you want to check it.
3. **Model**: Select a model from the dropdown. If you are unsure:
   - **OpenAI**: choose a recommended model or type any valid OpenAI model ID
   - **Anthropic**: choose a recommended Claude model or type any valid Anthropic model ID
   - **DeepSeek / Mistral / other profiles**: choose a recommendation or type any valid model ID for that provider
   - **Ollama**: type the name of the model you downloaded (e.g., `llama3.2`)
4. **Base URL**: required for Ollama/local/custom endpoints; the default Ollama URL is `http://localhost:11434`
5. Click **"Test Connection"**. The indicator in the header should turn green.

### Step 4: Select Your PDF Folder

In the **File Paths** section:

1. **PDF Folder**: Click **"Browse"** and navigate to the folder containing your PDFs. Click **"Select Folder"**. The path will appear in the field and the number of PDFs found will be shown.
2. **Output Folder**: This is where your results will be saved. The default `output` folder inside the tool's directory is fine. You can change it by clicking **"Browse"** if you prefer a different location (e.g., your desktop or a project folder).

### Step 5: Configure Processing Settings

In the **Processing Settings** section:

**Parallel Processing:**
- **Enable Parallel Processing** (checkbox): When checked, the tool processes multiple PDF files at the same time, like having several assistants working simultaneously. This is faster but uses more computer resources. Recommended: **checked**.
- **Max Workers** (number): How many files to process at once. Start with **3** and increase to 5 if your computer handles it well. If you get errors, reduce to 1 or 2.

**Rate Limit Delay (seconds):**
- This is a pause the tool takes between sending papers to the AI. It prevents you from overwhelming the AI service and getting blocked.
- **1.0 second** is a safe default. Increase to 2.0 if you encounter "rate limit" errors.

**Cache Settings:**
- **Enable Caching** (checkbox): When checked, the tool remembers which PDFs it has already processed. If you need to re-run processing (e.g., after a crash), it skips files already done. **Always keep this checked.** It saves time and money.

**Subfolder Settings:**
- **Include subfolders**: Off by default. Turn this on only if your selected PDF folder contains nested folders that should also be processed. Nested PDFs appear in outputs with relative names such as `chapter1/Smith_2022.pdf`.

Cache files are now JSON-only during normal app execution. Older `.pkl` cache files are not loaded automatically because pickle can execute unsafe data if a cache file has been tampered with. If you need legacy cache migration, do it manually only from a trusted copy of your own old output folder.

**Two-Stage Processing** (optional):
- When enabled, the tool first does a quick screen to decide if a paper qualifies, and only extracts detailed data from papers that pass the screening. This saves cost when many papers are likely to be excluded.

### Step 6: Set Your Research Criteria

Click **"Customize Screening & Extraction Criteria"**.

This is where you tell the AI exactly what criteria to apply to each paper. See Section 11 for a complete guide to writing effective criteria.

### Step 7: Start Processing

Click the large **"Start Processing"** button.

- The tool will begin reading each PDF, extracting the text, sending it to the AI, and recording decisions.
- Switch to the **Monitor** tab to watch progress in real time.
- You can click **"Stop Processing"** at any time to pause. Cached results will not be lost.

### Understanding the Monitor Tab

The **Monitor** tab shows:

- **Progress Bar**: A visual indicator of how many files have been processed out of the total.
- **Files Processed**: The count of completed files.
- **Time Elapsed**: How long processing has been running.
- **Processing Rate**: Files per minute (useful for estimating how long the full run will take).
- **API Tokens Used**: A running count of AI usage (helps you track cost).
- **Status Messages**: What the tool is currently doing.
- **Processing Log**: A detailed, timestamped record of every action — very useful for troubleshooting.

**Estimating time:** If the rate is 2 files/minute and you have 200 PDFs, expect about 100 minutes. Using parallel processing (3 workers) roughly triples the speed to ~6 files/minute.

### Step 8: Review Results

When processing completes (or at any point during), go to the **Results** tab to review what the AI found.

---

## 11. Customizing Your Research Criteria

This is one of the most important steps. The quality of your systematic review depends on how well you define your criteria.

### Accessing the Criteria Editor

In the **Setup** tab, click **"Customize Screening & Extraction Criteria"**.

A new window will open with two sections: **Screening Criteria** and **Data Extraction Fields**.

### Writing Screening Criteria

The AI uses your criteria exactly as you write them. Write them clearly and specifically.

#### Inclusion Criteria (papers you WANT to keep)

Examples for a medical research review:
```
INCLUSION CRITERIA:
• Study Type: Randomized controlled trials (RCTs) or quasi-experimental studies
• Population: Adult human participants (age 18+)
• Intervention: Any pharmacological or behavioral intervention for type 2 diabetes
• Outcome: At least one primary outcome measuring glycemic control (HbA1c, fasting glucose)
• Publication Year: 2015 to 2025
• Language: English only
• Publication Type: Peer-reviewed journal articles (no conference proceedings, editorials, or letters)
```

Examples for an education research review:
```
INCLUSION CRITERIA:
• Study Type: Any empirical study (quantitative or qualitative)
• Population: Primary or secondary school students (ages 5-18)
• Intervention: Technology-based learning interventions (apps, games, online platforms)
• Outcome: Measurable academic achievement or engagement outcomes
• Setting: Formal school environment
• Language: English or Spanish
• Publication Year: 2018 to present
```

#### Exclusion Criteria (papers you WANT to remove)

```
EXCLUSION CRITERIA:
• Animal studies or in vitro studies
• Review articles, systematic reviews, or meta-analyses
• Conference abstracts without full text
• Studies with fewer than 30 participants
• Studies without a control group
• Grey literature (theses, reports not peer-reviewed)
```

#### Tips for Writing Good Criteria

1. **Be specific**: "RCTs only" is better than "good studies."
2. **Use common terminology**: The AI knows standard research terminology (RCT, cohort study, cross-sectional, etc.).
3. **Separate inclusion from exclusion clearly**: Do not mix them.
4. **Test with known papers**: Find 5 papers you know should be included and 5 that should be excluded. Run them through and check whether the AI decides correctly.
5. **Iterate**: Refine your criteria if the AI is making systematic errors.

### Configuring Data Extraction Fields

After screening, the AI can extract specific information from included papers. Define what you want:

```json
{
    "title": "Full title of the paper",
    "authors": "Author names and institutions",
    "publication_year": "Year published",
    "journal": "Journal name",
    "study_design": "Research design (RCT, cohort, cross-sectional, etc.)",
    "sample_size": "Total number of participants",
    "age_range": "Age range of participants",
    "country": "Country or countries where the study was conducted",
    "intervention": "Description of the intervention or exposure",
    "comparison": "Control or comparison condition",
    "primary_outcome": "Main outcome measure and how it was assessed",
    "key_findings": "Main results and conclusions",
    "limitations": "Reported study limitations",
    "funding": "Funding sources"
}
```

You can add or remove any field depending on your review's needs.

### Saving Your Criteria

After writing your criteria, click **"Save"** or **"Apply"** in the criteria editor. The criteria are saved automatically and will persist the next time you open the tool.

---

## 12. Advanced Settings Explained

In the **Setup** tab, click **"Advanced Config"** to access fine-tuning options. You do not need to change these for basic use.

### Text Processing Settings

**Max Text Characters (default: 100,000):**
- PDFs are converted to text. Very long papers (books, theses) produce very long texts. This setting limits how much text is sent to the AI at once.
- 100,000 characters is about 15,000 words — enough for any typical research paper.
- Reduce if you encounter "too long" errors.

**Section boundaries**

The default limit applies per request. Full-text screening and extraction read the converted text in overlapping sections, keeping the original order. When available, paragraph and section boundaries guide splits. Mixed eligibility decisions and conflicting extracted values may require human review. Skipped cover pages, removed references and images without readable text are outside this coverage.

Verification may send a second request for missing or ambiguous fields. Budget for additional requests on long papers and review each "Not reported" answer before using it.

### AI Behavior Settings

**Temperature (default: 0.05):**
- Controls how "creative" the AI is. At 0.05 (nearly zero), the AI is very consistent and deterministic — it will give the same answer every time for the same paper. This is what you want for systematic reviews, which require reproducibility.
- Do not increase this above 0.2 for systematic review work.

**Max Tokens per Response (default: 4,000):**
- The maximum length of the AI's response for each paper. 4,000 tokens (~3,000 words) is enough for detailed extraction.
- Increase to 8,000 if you need very detailed extractions.

**Max Retries (default: 3):**
- If the AI fails to respond (network error, server busy), the tool tries again this many times before marking a file as an error.

**Retry Delay (seconds, default: 0.5):**
- How long to wait between retries.

### Saving and Loading Configurations

To save your current configuration (AI provider, model, criteria, paths, and processing settings):
1. In the **Setup** tab, click **"Save Settings"**.
2. Choose a location and filename (e.g., `diabetes_review_settings.json`).

To load a saved configuration:
1. Click **"Load Settings"**.
2. Select the saved `.json` file.

This is very useful when managing multiple review projects.

API keys are not written to saved JSON settings files. When OS keyring support is available, the desktop GUI stores API keys in your operating system credential manager; otherwise the key stays in memory for the current session or can be supplied through an environment variable such as `SLR_API_KEY`.

The Web App stores non-secret settings in `webapp_settings.json`, but it does not write API keys to that file.

---

## 13. Understanding Your Results

After processing, results are saved in your chosen output folder. The tool generates several files.

### Output Files Overview

| File Name | Format | Contents |
|---|---|---|
| `screening_results_TIMESTAMP.xlsx` | Excel | All papers with screening decisions |
| `screening_results_TIMESTAMP.csv` | Spreadsheet | Same as above, compatible with any spreadsheet app |
| `extraction_results_TIMESTAMP.xlsx` | Excel | Detailed extracted data from included papers |
| `extraction_results_TIMESTAMP.csv` | Spreadsheet | Same as above |
| `processing_summary_TIMESTAMP.txt` | Text | Statistics and summary of the processing run |
| `audit_TIMESTAMP.jsonl` | JSON Lines | Non-secret audit ledger for cache and LLM decisions |
| `slr_automation.log` | Text | Detailed log of every action (for troubleshooting) |

`TIMESTAMP` is replaced with the date and time of the run (e.g., `screening_results_2026-02-26_14-30.xlsx`).

### Reading the Screening Results File

Open the Excel file. You will see columns including:

**Filename / Reference ID**
- The name of the PDF file or the reference identifier from your database export.

**Decision**
- What the AI decided:
  - **Likely Include**: The paper appears to meet your inclusion criteria.
  - **Likely Exclude**: The paper does not meet your criteria.
  - **Flag for Review / Flag for Human Review**: The AI was uncertain. You must review this paper yourself.
  - **Error**: The file could not be processed (e.g., a scanned image PDF without text layer, or corrupted file).

**Reasoning**
- The AI's explanation for its decision. Read this carefully. If the reasoning seems wrong, the paper deserves a closer look.

**Processing Time**
- How many seconds it took to process this paper.

**API Tokens**
- How many tokens were reported for this paper, when the provider exposes token usage. This helps estimate cost, but exact billing depends on the provider.

**Text Length**
- How many characters of text were extracted from the PDF.

### Reading the Extraction Results File

For papers marked "Include", the extraction file shows all the fields you defined in your criteria, filled in by the AI (title, authors, sample size, methodology, findings, etc.).

**Important**: Always verify extracted data against the actual papers before publication. Performance varies by topic, criteria clarity, model, and corpus. Treat AI extraction as a first draft that requires human review.

### Viewing Results in the Application

Go to the **Results** tab to see a summary table of decisions inside the application. You can:
- Filter by decision type.
- Click a row to see the full reasoning.
- In Web App Workspace mode, review AI suggestions separately from the human final decision.
- Save human Include / Exclude / Maybe decisions with a rationale.
- For full-text Exclude decisions in Workspace mode, choose an exclusion reason.
- Export filtered results.

### Understanding the Processing Summary

The text file `processing_summary_TIMESTAMP.txt` contains a report including:
- Total files processed
- Number of successes and failures
- Decision breakdown (how many included, excluded, flagged, errors)
- Processing speed (files per minute)
- Total processing time
- Total API tokens used, when available

### Understanding the Audit Ledger

Each processing run also creates an `audit_TIMESTAMP.jsonl` file. This file is useful for reproducibility because it records non-secret metadata about each LLM-related decision.

Audit records may include:
- Provider and provider profile
- Model ID
- Prompt hash, not the full prompt text
- Text hash, not the full paper text
- Cache key and cache hit/miss status
- Parse status
- Retry count and error category if a call failed
- Token count when available from the provider

The audit ledger does **not** store API keys, raw secrets, full prompts, or full paper text.

### Understanding the Cache

Runtime cache loading is JSON-only. Old `.pkl` cache files are not loaded automatically.

The cache is configuration-aware. If you change the provider, model, prompt, extraction fields, advanced configuration, stage, cache schema, or normalized paper text, the tool creates a different cache entry instead of reusing stale results.

---

## 14. Cost Guide — Free and Paid Options

Understanding your costs prevents surprises on your billing statement.

Provider pricing changes frequently; always check the provider pricing page before large runs. The examples below explain how token usage works, but they are not price guarantees.

### How AI Pricing Works

AI providers charge per **token**. A token is roughly 4 characters of text, or about ¾ of a word.
- A typical research abstract is about 250 words ≈ 330 tokens of input.
- A full research paper is 5,000–10,000 words ≈ 6,600–13,000 tokens of input.

You are charged for both input tokens (what you send to the AI) and output tokens (what the AI sends back to you).

### Token Usage Examples

**Screening 1,000 abstracts with a balanced cloud model:**
- Each abstract ≈ 400 tokens input + 200 tokens output = 600 tokens
- 1,000 abstracts × 600 tokens = 600,000 tokens
- Cost: multiply this by the provider's current input/output token pricing

**Extracting data from 200 full PDFs with a balanced cloud model:**
- Each paper ≈ 10,000 tokens input + 1,000 tokens output = 11,000 tokens
- 200 papers × 11,000 tokens = 2,200,000 tokens
- Cost: check current provider pricing; full-text extraction is usually the main cost driver

**Full review: 3,000 abstracts screened + 150 PDFs extracted:**
- Total cost varies by model, provider pricing, paper length, and extracted field count

### Provider Cost Notes

| Provider type | Cost note | Privacy note |
|---|---|---|
| Ollama / local models | No cloud API bill, but uses your computer's CPU/GPU/RAM | Most privacy-preserving path |
| Direct cloud providers | Check the provider pricing page | Paper text is sent directly to that provider |
| Router providers such as OpenRouter | Check both router and selected model/provider terms | Adds an additional third party |
| Custom endpoints | Depends on where and how the endpoint is hosted | You are responsible for endpoint privacy |

### Tips to Minimize Costs

1. **Always enable caching** — If you restart a run or re-process files, the cache prevents re-charging for completed files.
2. **Test with 5–10 papers first** — Check that your criteria and settings are correct before running all 3,000.
3. **Use smaller models for abstract screening** — gpt-5.4-mini, gpt-5.4-nano, or claude-haiku-style models are usually sufficient for title/abstract screening.
4. **Use larger models only for extraction** — If you need high-quality extraction, upgrade only for the full-text stage.
5. **Slow down if needed** — If you hit rate limits, reduce Max Workers and increase Rate Delay.
6. **Monitor tokens in real time** — The Monitor tab shows running token usage so you can stop if costs climb unexpectedly.

---

## 15. Troubleshooting Common Problems

### "The application does not open at all"

**Cause**: Python or required packages are not installed.

**Solution**:
1. Double-click `install_dependencies.bat` again.
2. If it shows errors, open Command Prompt and type `pip install -r requirements.txt` and read the error message carefully.
3. Make sure you are running Python 3.8 or newer: open Command Prompt and type `python --version`.

---

### "No PDF files found"

**Cause**: The tool cannot find any PDF files in the selected folder.

**Solution**:
1. Check that your folder actually contains files ending in `.pdf` (lowercase).
2. If files are `.PDF` (uppercase), rename them.
3. Make sure you selected the correct folder using the "Browse" button.
4. Check that the PDF files are not corrupted or password-protected.

---

### "API Key Error" or "Authentication failed"

**Cause**: The API key is incorrect, expired, or has no credit.

**Solution**:
1. Log into your AI provider's website and verify the key is still active.
2. Copy the key again carefully — there are sometimes hidden spaces at the beginning or end when pasting.
3. Check your account has credit/payment set up.
4. Use the **"Test Connection"** button in the Setup tab to see the exact error message.

---

### "Rate Limit Error" or "Too many requests"

**Cause**: You are sending papers to the AI faster than your account tier allows.

**Solution**:
1. Increase the **Rate Delay** setting to 2.0 or 3.0 seconds.
2. Reduce **Max Workers** to 1 or 2.
3. Wait 5–10 minutes and try again. Rate limits often reset automatically.
4. If this happens frequently, upgrade your API plan.

---

### "Ollama connection failed"

**Cause**: Ollama is not running on your computer.

**Solution**:
1. Open Command Prompt and type `ollama serve`. Leave this window open.
2. Make sure the **Base URL** in the tool is set to `http://localhost:11434`.
3. Verify a model is downloaded: in Command Prompt, type `ollama list`.
4. If no models appear, type `ollama pull llama3.2` to download one.

---

### When a model rejects a long input

Reduce **Max Text Characters** in Advanced Config. Leave room for the instructions and the model response. Smaller sections can require more calls. If the converted text is incomplete, check the PDF for scanned pages, tables and figures that need manual review.

---

### "Processing stopped unexpectedly"

**Cause**: Various — network dropout, AI server error, or memory issue.

**Solution**:
1. Check the **Processing Log** in the Monitor tab for the last error message.
2. Verify your internet connection.
3. Re-run processing. Because caching is enabled, completed files will not be re-processed.
4. If RAM is an issue (common with large PDFs), reduce Max Workers to 1 and try again.

---

### Web App counters, results, or exports look wrong

**Cause**: Older builds could show stale PDF decision counters or report visibility after processing. Version `3.5.3` fixes the known stale WebApp PDF counters/results/report issue by deriving counters from the actual result records and surfacing report errors.

**Solution**:
1. Confirm you are running version `3.5.3` or newer.
2. Refresh the browser page and open the Results stage again.
3. Check the server terminal and `slr_automation.log` for report-generation warnings.
4. If exports are missing, check the output folder for the generated `.xlsx`, `.csv`, summary, and audit files.
5. Keep the Web App local at `127.0.0.1`; do not run it as a public or shared server.

---

### "Some papers show 'Error' in the decision column"

**Cause**: Individual PDFs failed to process. Common reasons include:
- Scanned image PDFs (no text layer — text cannot be extracted)
- Password-protected PDFs
- Corrupted files
- Very unusual PDF formatting

**Solution**:
- Open the log file (`slr_automation.log`) for the specific error.
- For scanned PDFs, you need to use OCR (Optical Character Recognition) software first to add a text layer (e.g., Adobe Acrobat, ABBYY FineReader, or free tools like OCRmyPDF).
- Move problematic files out of the folder and process them separately after fixing them.

---

### The AI is making wrong decisions on papers that clearly match my criteria

**Solution**:
1. Review and rewrite your inclusion/exclusion criteria to be clearer and more specific.
2. Test with 10 known papers (5 that should be included, 5 that should not). Analyze where the AI goes wrong.
3. Try a more capable model (e.g., switch from a balanced/cost model to a quality model).
4. Add example decisions to your criteria prompt: "For example, a paper titled 'Effect of metformin on HbA1c in type 2 diabetics' SHOULD be included; a paper titled 'Review of diabetes treatments' SHOULD be excluded."

---

## 16. Frequently Asked Questions

**Q: Is my data safe? Does the AI company read my papers?**

A: When using cloud providers (OpenAI, Anthropic, Gemini, DeepSeek, Mistral, and others), your paper text may be sent to their servers for processing. Check each provider's privacy policy and data-use terms before processing sensitive or unpublished material. Router providers such as OpenRouter add another third party. For maximum privacy, use Ollama or another local endpoint you control.

---

**Q: Will the AI make mistakes? Is it reliable enough for a real systematic review?**

A: Yes, AI can make mistakes. You must review its decisions, particularly:
- All papers marked "Flag for Review" (you must decide these yourself).
- A random 5–10% sample of papers marked "Exclude" to verify accuracy.
- All included papers before using them in your review.

Performance varies by topic, criteria clarity, model, and corpus. Use the AI as a first pass, then apply your expert judgment. Human verification is required.

---

**Q: Do I still need to follow PRISMA reporting guidelines?**

A: Yes. This tool supports PRISMA-aligned workflows, but you still need to:
- Document your search strategy.
- Report the numbers at each PRISMA stage (identified, duplicates removed, screened, excluded, included).
- Justify your inclusion/exclusion criteria.
- Report that AI-assisted screening was used and describe how.
- Ensure final PRISMA reporting and methodological integrity yourself.

In Workspace Mode, use **Generate workspace exports** to create PRISMA-ready counts and a conservative `methods_disclosure.md` draft. Check these outputs against your protocol, search logs, and final human decisions before reporting.

---

**Q: Can I use this tool for a scoping review, not just a systematic review?**

A: Yes. The tool works for scoping reviews, rapid reviews, umbrella reviews, and any structured literature search where you need to screen many papers against defined criteria.

---

**Q: The AI extracted incorrect information from a paper (e.g., wrong sample size). What do I do?**

A: Manual verification of extracted data is always required. Use the tool's extraction as a first draft and check all critical data points against the original papers. This is standard practice in systematic reviews even with human extractors.

---

**Q: Can I use this tool for papers in languages other than English?**

A: Yes. The AI can process papers in multiple languages. However, your performance may vary by language. Write your criteria in the same language as your papers, or write criteria in English and note that papers may be in other languages.

---

**Q: My university has restrictions on using AI tools. Can I still use this?**

A: Check your institution's policies. Most universities now have guidance on acceptable AI use in research. Key considerations:
- **Transparency**: Disclose AI use in your methods section.
- **Verification**: All AI decisions must be human-verified.
- **Data privacy**: Use local models (Ollama) if your papers are confidential or unpublished.

---

**Q: Can multiple people use the same project simultaneously?**

A: Not directly — this is a single-user desktop application. However, you can share the output folder on a network drive and have multiple team members review results simultaneously. For multi-user screening (the gold standard is dual independent screening), each reviewer can run the tool separately and compare results.

---

## 17. Best Practices for Researchers

### Before You Start

1. **Write your protocol first** — Decide your research question (PICO/PICOS framework is common), inclusion/exclusion criteria, and data extraction fields before touching the tool. A well-written protocol leads to better AI screening.
2. **Do a pilot test** — Before processing all 3,000 papers, process 20–30 known papers (including both ones you know should be included and excluded) to calibrate the AI.
3. **Start small** — Run 10 PDFs first to confirm your settings, criteria, and output format are correct.

### During Processing

4. **Keep caching enabled** — Always. This is your safety net if processing is interrupted.
5. **Monitor the token counter** — Stop early if costs are much higher than expected.
6. **Save your settings** — Use "Save Settings" to preserve your configuration for each project.

### After Processing

7. **Review all "Flag for Review" papers** — These must be human-decided.
8. **Audit a random sample of "Exclude" decisions** — Check 5–10% of excluded papers to verify the AI is not incorrectly excluding relevant papers.
9. **Cross-validate extraction data** — Spot-check 10–20% of extracted data against the original papers.
10. **Document your AI use** — For your methods section, record: which AI provider and model you used, how you configured the criteria, and what human verification steps you took.

### For Collaborative Projects

11. **Share criteria files** — Export your criteria and give them to collaborators so everyone uses the same settings.
12. **Use dated output folders** — Name your output folders with dates (e.g., `output_2026-02-26`) to keep different processing runs organized.
13. **Back up results regularly** — Copy output files to a cloud drive or external storage after each processing run.

---

## 18. Keyboard Shortcuts

These shortcuts work when the application window is in focus:

| Shortcut | Action |
|---|---|
| `F5` | Start Processing |
| `F6` | Stop Processing |
| `F1` | Go to Help tab |
| `Ctrl + S` | Save Settings |

---

## 19. Glossary of Terms

**Abstract**: A short summary (usually 150–300 words) at the beginning of a research paper. In PRISMA, you first screen abstracts before reading full papers.

**AI Suggestion**: A recommendation produced by the AI, such as include or exclude. In Workspace mode this is not final until a human reviewer accepts or overrides it.

**API (Application Programming Interface)**: A communication channel that allows this tool to send your papers to an AI service over the internet and receive results.

**API Key**: A unique password/identifier that connects your account to an AI provider. Keep it confidential.

**Caching**: Saving the results of completed work so they do not need to be repeated if the process is interrupted.

**CONSORT**: A reporting standard similar to PRISMA, specifically for randomized controlled trials.

**CSV (Comma-Separated Values)**: A basic spreadsheet file format that can be opened with Excel, Google Sheets, or any data analysis software.

**Deduplication**: The process of removing duplicate records that appear multiple times (often because the same paper was found in multiple databases).

**Excel (.xlsx)**: A Microsoft Office spreadsheet format. The tool generates Excel files with color-coded results.

**Extraction**: Pulling specific information from papers (e.g., sample size, methods, findings) and recording it in a structured format.

**Human Decision**: The final Include, Exclude, or Maybe status saved by a researcher in the Workspace review queue.

**Imported Reference Record**: A workspace record created by parsing a reference file such as RIS, BibTeX, CSV, or text. In the workspace database this uses `record_origin = imported_reference`.

**Manual Record**: A workspace record origin reserved for future manually created records. Manual record entry is not implemented yet.

**Methods Disclosure**: A generated Markdown file in the workspace export bundle that summarizes local-first use, imported sources, deduplication, record origins, AI provider/model metadata where available, AI-suggestion wording, human-final decision wording, full-text exclusion reason handling, timestamp, and limitations.

**PICO / PICOS**: A framework for defining systematic review research questions: Population, Intervention, Comparison, Outcome, (Study design). Commonly used to derive inclusion/exclusion criteria.

**PDF-only Record**: A workspace record created from an uploaded PDF when no imported reference metadata is linked to that PDF. PDF-only records can be reviewed, but they are counted separately from imported reference records.

**PRISMA**: Preferred Reporting Items for Systematic Reviews and Meta-Analyses. An international standard workflow and reporting checklist for systematic reviews.

**PRISMA-ready Counts**: Workspace database counts prepared for checking and reporting, such as imported records, active unique records, duplicates hidden from active screening, human included/excluded decisions, AI-only unfinalized suggestions, and full-text exclusions by reason. They still require human checking.

**Provider**: An AI company whose AI models this tool connects to (OpenAI, Anthropic, DeepSeek, Mistral, Google, Ollama).

**RIS Format**: A standard file format for sharing reference lists between academic database software and reference managers (e.g., Zotero, Mendeley, EndNote). Files end in `.ris`.

**Screening**: The process of reading paper titles and/or abstracts to decide whether they meet inclusion criteria.

**SLR (Systematic Literature Review)**: A rigorous, reproducible method for identifying, evaluating, and synthesizing all available evidence on a research question.

**Token**: A unit of text processed by AI. Roughly 4 characters or ¾ of an English word. AI providers charge per token.

**Two-stage processing** runs an opening excerpt through the screen first. An error or an exclusion with a matching excerpt stops processing for that PDF. An unsupported exclusion proceeds to full-text review. Check first-pass flags and exclusions against the source.

**Model**: A specific version of an AI (e.g., gpt-5.4-mini is one model made by OpenAI). Different models have different capabilities and prices.

**LLM (Large Language Model)**: A type of AI trained on vast amounts of text, capable of reading, understanding, and generating human language. The AI powering the screening and extraction in this tool is an LLM.

**Ollama**: A free, open-source program that lets you run AI models on your own computer without internet access or any fees.

**Parallel Processing**: Running multiple tasks at the same time. When enabled, the tool processes several PDF files simultaneously instead of one at a time.

**Rate Limit**: A restriction set by AI providers on how many requests you can make per minute. If exceeded, you receive an error and must slow down.

**Temperature**: A setting that controls how predictable vs. creative an AI's responses are. For systematic reviews, use a very low temperature (close to 0) so results are consistent and reproducible.

**Workspace**: A local project folder containing `workspace.sqlite3`, `workspace.json`, and subfolders for imports, PDFs, exports, cache, and audit files.

---

*This guide covers the tool's full functionality as of version 3.6.2*

*For systematic reviews, always consult your institution's research methods guidance and report AI-assisted screening transparently in your methods section.*

---

## 20. Web Application — Browser-Based Interface

The SLR Assistant includes a **browser-based web application** in the `WebApp/` folder. This is an alternative to the desktop GUI. Everything runs locally in your browser and on a Flask server bound to `127.0.0.1` on your own computer. It is not intended for public deployment, shared servers, or multi-user hosting.

Version `3.6.2` includes a redesigned Workspace start screen and navigation, a persistent human review queue foundation, AI suggestions treated as non-final, human Include / Exclude / Maybe decisions as final, reference-list search and pagination, recent workspace cards, and workspace export bundles with PRISMA-ready counts and a methods disclosure draft generated from the workspace database. AI results are stored as suggestions; human decisions are stored separately as final decisions. The Web App also labels Workspace Mode versus Legacy Mode and explains filtered queue counts so large imports are not confused with small filtered review views.

### What Is Different About the Web App?

| Feature | Desktop GUI | Web App |
|---|---|---|
| Interface | Tkinter window | Browser (any) |
| Launch | `python slr_gui.py` | `python -m WebApp.app` then open browser |
| Workflow | Tab-based | 4-stage pipeline |
| AI Enhance | Not available | One-click criteria improvement |
| Workspace mode | Not changed | Local project folder with SQLite state |
| Human review queue | Not changed | Persistent AI suggestions and human decisions |
| PDF Manager | Folder picker | Upload + list + view + delete |
| Help | In-app Help tab | Slide-in guide drawer (9 topics) |
| Settings persistence | JSON file | JSON file (auto-save) |
| Multi-user | No | No (single-user server) |

### 20.1 Launching the Web App

**Step 1. Install the project dependencies**

From the repository root, run `setup.bat` on Windows or activate a virtual environment and run `python -m pip install -r requirements.txt`.

**Step 2: Launch**

*Windows (recommended):*
- Navigate to the `WebApp` folder
- Double-click `run.bat`

*Any OS:*
1. Open a terminal / command prompt
2. Activate your virtual environment:
   - Windows: `.venv\Scripts\activate`
   - macOS/Linux: `source .venv/bin/activate`
3. In the project root, run `python -m WebApp.app`.
4. Open [the local web application](http://127.0.0.1:5000).

You should see the SLR Assistant web interface load in your browser. Keep the terminal window open — it is the server. Closing it will stop the app.

Do not expose this local Flask app to the public internet or run it as a shared team server. It is designed for one researcher at a time on the same computer.

### 20.2 Workspace Mode

Workspace mode lets the Web App behave more like a project-based research workflow instead of a single temporary run.

At the top of the Web App, use the workspace bar to:
- **Create** a new workspace folder.
- **Open** an existing workspace folder.
- Reopen a workspace from the **Recent** list.
- **Close** the workspace and return to legacy run-based behavior.

The Web App now labels the current mode clearly:
- **Workspace Mode - saved locally**: recommended for systematic and scoping reviews. References, PDFs, AI suggestions, human decisions, and audit events are saved in the local workspace.
- **Legacy Mode - one-off run**: useful for quick processing, but not a persistent review project.

A workspace folder contains:

```text
workspace_name/
├── workspace.sqlite3
├── workspace.json
├── imports/
├── pdfs/
├── exports/
├── cache/
└── audit/
```

In workspace mode:
- Uploaded reference files are copied into `imports/`.
- Parsed reference records are saved in `workspace.sqlite3`.
- Uploaded PDFs are stored in `pdfs/`.
- PDF metadata is saved with original filename, display name, relative path, size, and hash when available.
- Records are counted by origin:
  - `imported_reference`: records parsed from RIS, BibTeX, CSV, or text reference imports.
  - `pdf_only`: records created from PDFs that do not yet have imported reference metadata.
  - `manual`: reserved for future manual record creation.
- AI screening outputs are saved as suggestions.
- Human Include / Exclude / Maybe decisions are saved separately.
- Workspace exports are generated under `exports/<export_id>/` and use workspace-relative paths.
- Workspace audit events record non-secret actions.

The workspace database does **not** store API keys, full prompts, raw provider request bodies, or full paper text. Paths stored in the database are relative to the workspace folder.

If no workspace is open, the Web App keeps its legacy run-based behavior.

When a workspace is open, a progress panel shows persistent database counts: sources imported, imported reference records, PDF-only records, manual records, total records, PDFs uploaded, review items, AI suggestions, human decisions, pending items, and included/excluded/maybe decisions.

### 20.3 The Four Stages

The web app organises the full review workflow into four sequential stages, accessible by clicking the tabs at the top of the page.

#### Stage 1 — Configure

This is where you set up your AI connection.

1. Select your **AI Provider** from the dropdown. The provider panel shows where paper text is sent.
2. Paste your **API Key** from the provider's dashboard. The Web App uses it for the current browser session and does not save it to `webapp_settings.json`.
3. Choose a **Model** from the list, or type a custom model ID in the text box below the dropdown (useful for newly released models not yet in the built-in list — e.g., `gpt-5.5`, `gpt-5.4-mini`, `claude-opus-4`).
4. For **Ollama**, **LM Studio**, **vLLM**, **LocalAI**, or **Custom** providers, also enter the **Base URL** (default for Ollama: `http://localhost:11434`).
5. Click **Test Connection** to verify everything is working. A green indicator confirms success.

Your non-secret settings (provider, model, Base URL, and criteria) are **saved automatically** between sessions.

#### Stage 2 — Ingest & Screen

This stage covers importing references and optional abstract screening.

**Step A — Upload Reference File**

Export your search results from an academic database and upload here. Supported formats:
- `.ris` — from PubMed (NBIB → RIS format), Scopus, Web of Science, Embase
- `.bib` — BibTeX from Web of Science, Mendeley, Zotero
- `.csv` — from Scopus or Web of Science (must include Title and Abstract columns)

Drag the file onto the upload zone, or click to browse.

**Step B — Parse & Deduplicate**

- **Parse File**: Extracts title, authors, year, abstract, DOI from the file. A chip shows how many records were found.
- **Deduplicate**: Removes duplicates in two passes — exact DOI matches first, then fuzzy title matching (≥ 90% similarity). The chip shows how many were removed and how many unique records remain.

After parsing or deduplication, the Web App shows an import summary with the imported file name, records imported, duplicate count if deduplication has been run, records kept after deduplication, source count, and a suggested next action.

**Step C — AI Abstract Screening (optional)**

1. Write your **Screening Criteria** in the text area (inclusion and exclusion rules). Click **Enhance** to have the AI improve and restructure your criteria automatically.
2. Click **Screen Abstracts** to begin. The AI reads each abstract and returns a decision.
3. You can stop and restart at any time. Results appear in the table below as they arrive.
4. If a workspace is open, each AI result is saved as a suggestion in the workspace review queue. It is not a final human decision.

**Screening decisions:**
- **Likely Include** — abstract meets your criteria
- **Likely Exclude** — abstract does not meet criteria
- **Flag for Review** — the AI is uncertain; you must decide manually

#### Stage 3 — Full-Text Processing

This stage processes complete PDF papers.

**Upload PDFs**

Drag PDF files onto the upload zone. After uploading, a **PDF file table** appears showing:
- Filename and file size
- **View** button — opens the PDF in a new browser tab
- **Delete** button — removes a single file
- **Add More** — upload additional files to the same batch
- **Clear All** — removes all uploaded files

**Processing Options**

- **Parallel Processing**: Process multiple PDFs simultaneously (faster). Default: on.
- **Max Workers**: Number of simultaneous processes (default: 3). Reduce to 1–2 if you see rate-limit errors.
- **Rate Delay (s)**: Request spacing used to reduce provider rate-limit errors. Increase to 2-3 seconds for rate-sensitive providers, and reduce Max Workers if errors continue.
- **Two-stage screening** starts with an opening excerpt. An exclusion without both a matching criterion and excerpt proceeds to full-text review. An error or an exclusion with matching evidence stops that paper. Both stage decisions remain available for review. The processing counts use distinct files.
- **Reuse cached model results** requires matching source text, exact rendered messages, provider, model and processing settings. Old cache entries use a different format and will miss.
- **Keep full paper text on disk** is off initially. Turn it on only if you want an additional text copy for the viewer. To remove those copies from a workspace, use **Clear workspace text copies**. This covers the whole project, including text shared by several PDFs. The originals, saved results, quotes, exports and decision history remain.
- **Attach PDF** on an imported reference links a new report to the reference. The generic upload area accepts independent reports. Check repeated file warnings and reconcile reports of the same study before reporting study counts.
- **Review hidden duplicates** lists inactive records. Restore false matches there. A restored record stays separate when you run deduplication again.
- **Include Subfolders**: Off by default. When enabled, PDFs inside nested folders are listed and processed using clear relative names such as `folder/Paper.pdf`.

**Screening Prompt & Extraction Fields**

Both text areas have an **Enhance** button that sends the current text to your AI and returns an improved, structured version. You can revert to the original text with one click.

- **Screening prompt** requires eligibility criteria. Write plain instructions or place one `{text}` marker in the instructions to specify where the excerpt belongs.
- **Extraction fields** accepts one field per line. Each response must contain both an answer and a matching source quote, or “Not reported” for both. The exported quote offsets refer to the converted document. Check the original article to verify each inference. Failed extractions remain visible separately from successful ones.

Click **Start Processing** to begin. The **Processing Monitor** shows live progress, counts by decision, files per minute, token usage, and a timestamped log.

If a workspace is open, full-text screening results are also saved as AI suggestions in the workspace review queue.

#### Stage 4 — Results & Export

After processing, go to Stage 4 to review and export your results.

**AI Processing Run Summary**

Counts at the top show identified, screened, included, excluded, flagged, and failed records for the current AI-assisted processing run. These are not human-final PRISMA-ready counts.

**Screening Results Table**

- Filter by decision type (Include / Exclude / Flag / Error)
- Search by filename or reasoning text
- Click any row to open the full AI reasoning in a detail panel
- Export to `.xlsx` with one click

**Workspace Review Queue**

When a workspace is open, Stage 4 also shows a **Workspace Review Queue** card. It separates AI suggestions from human final decisions.

For each review item, you can:
- Filter by stage, status, and record origin.
- See the AI suggestion and rationale.
- Accept the AI suggestion as a human decision.
- Save a human Include, Exclude, or Maybe decision.
- Write a rationale or note.
- Choose an exclusion reason for full-text excludes.

The queue also shows how many items are visible versus how many review items exist in the current scope. If you import 900 references but see only 5 rows, the explanation may say that only 5 are visible because Status is set to Suggested, or because the origin filter is set to PDF-only records. Use **Clear filters** or **Show all** to return to the full queue.

Origin meanings in the queue:
- **Imported references**: records imported from database/reference-manager files.
- **PDF-only records**: records created from PDFs without imported reference metadata. They can still be reviewed, but they are counted separately from database/reference imports.
- **Manual records**: reserved for future manual-entry workflows.

Status meanings:
- **Pending**: no AI or human decision yet.
- **Suggested**: AI has suggested a decision, but no human final decision exists.
- **Included**: a human saved Include.
- **Excluded**: a human saved Exclude.
- **Maybe**: a human saved Maybe.
- **Failed**: processing failed or produced an error.

For full-text Exclude decisions, the Web App requires an exclusion reason. This supports later workspace reporting data and full-text exclusion counts by reason.

**Workspace Exports**

When a workspace is open, Stage 4 also shows a **Workspace Exports** card. Click **Generate workspace exports** to write a new export bundle under:

```text
workspace_name/
└── exports/
    └── export_YYYYMMDD_HHMMSS_xxxxxxxx/
```

The bundle includes:
- `workspace_screening_decisions.csv`
- `workspace_screening_decisions.xlsx`
- `workspace_review_items.csv`
- `workspace_ai_suggestions.csv`
- `workspace_human_decisions.csv`
- `workspace_full_text_exclusions.csv`
- `prisma_ready_counts.json`
- `prisma_ready_counts.csv`
- `methods_disclosure.md`
- `export_manifest.json`

The main screening decision export includes record metadata, record origin, deduplication state, active/inactive status, AI suggestion fields, human final decision fields, reviewer, timestamp, full-text exclusion reason when available, linked PDF display name, and source filename/count information where practical.

Important interpretation rules:
- Human final decisions override AI suggestions in export fields.
- AI-only suggestions are labeled as not final.
- Duplicate/inactive records are retained in audit exports but excluded from active screening counts.
- PDF-only records are distinguishable from imported reference records.
- PRISMA-ready counts are derived from the workspace database and should be checked before reporting.
- Counts that cannot yet be represented accurately are marked `not_available` rather than fabricated.

**Extraction Results Table**

Structured data extracted from included papers. Each column is one of your defined fields. Export to `.xlsx`.

### 20.4 AI Enhance Feature

Any text area for criteria writing has an **Enhance** button in the top-right corner of its label row. Clicking it:

1. Sends the current text to your configured AI provider
2. Uses a detailed system prompt to restructure and improve the content:
   - *Screening Criteria* → adds INCLUSION/EXCLUSION sections, PICO structure, precise language
   - *Screening Prompt* → rewrites as AI evaluator instructions with a three-decision rule
   - *Extraction Fields* → cleans to snake_case, adds standard SLR fields, organises logically
3. Replaces the textarea content with the improved version
4. Shows a **Revert** bar so you can restore the original with one click

This uses your already-configured API key — no extra setup needed.

### 20.5 Help & Guide Drawer

Click the **Guide** button in the top-right corner of the screen to open the in-app help drawer. It contains nine sections:

1. **Quick Start** — 5-step walkthrough
2. **AI Providers** — setup instructions for native providers and OpenAI-compatible profiles
3. **1 · Configure** — every setting explained
4. **2 · Ingest & Screen** — file formats, parse, dedup, screening decisions
5. **3 · Full-Text Processing** — all processing options
6. **4 · Results & Export** — understanding decisions, export formats
7. **Writing Criteria** — examples for medical and education reviews, extraction fields
8. **Cost Guide** — per-provider cost table, cost-saving tips
9. **Disclaimer** — what the tool is and is not, researcher responsibilities, academic integrity, data privacy, MIT license text, and a pre-publication checklist

### 20.5 Settings Persistence

The web app automatically saves your configuration to `webapp_settings.json` in the `WebApp/` folder every time you change:
- AI provider or model selection
- Custom model ID
- Base URL
- Screening criteria

These settings are restored the next time you load the page.

> **Note:** `webapp_settings.json` does **not** contain your API key. If you need maximum privacy for paper text, use Ollama/local models; cloud LLM providers may receive extracted paper text through their APIs, and router providers such as OpenRouter add another third party.

### 20.6 Important Limitations

The web app is designed as a **single-user, local-server application**. It is not intended for deployment on a public web server because:
- The in-memory session stores one user's state at a time
- It is intentionally bound to localhost for use by the researcher sitting at the same computer
- API keys are not saved by the Web App, but they are still sent to the selected provider when you run cloud LLM requests
- There is no authentication layer, tenant separation, or production hardening

If you need team or remote-server use, treat that as a separate product requiring a security review and redesign rather than exposing this local Web App to a network.
