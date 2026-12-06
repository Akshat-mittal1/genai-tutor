# GenAI Personalized Intelligent Tutoring System

A study assistant that answers from your notes and the web, checks facts, makes quizzes and tells you what to study next.

## Setup on Windows

### Step 1: Install Python (once)
1. Go to <https://www.python.org/downloads/release/python-31317/>
2. Under *Files*, download **Windows installer (64-bit)**. Use 3.13.17: the newer 3.13.18 has no Windows installer.
3. Run it, **tick "Add python.exe to PATH"**, then click Install.

If you use the newer *Python install manager* instead, open Command Prompt and run `py install 3.13`.
If Python 3.12 or 3.13 is already installed, skip this step.

### Step 2: Get the free Groq key (the AI)
1. Open <https://console.groq.com> and sign up.
2. Open **API Keys**, then **Create API Key**.
3. Copy the key (it starts with `gsk_`). It is shown only once.
4. Stay on the free plan. You do not need to add a payment card.

### Step 3: Get the free Tavily key (web search)
1. Open <https://app.tavily.com> and sign up.
2. Copy the API key from the dashboard (it starts with `tvly-`).

### Step 4: Install the project
1. Right-click `genai-tutor.zip` and choose **Extract All**. Use a short folder such as `C:\Projects`.
2. Open the `genai-tutor` folder and double-click **`setup.bat`**.
3. Wait for **SETUP COMPLETE**. If Windows shows "Windows protected your PC", click *More info*, then *Run anyway*.

### Step 5: Run and connect
1. Double-click **`run.bat`**. The app opens in your browser at <http://localhost:8501>.
2. In the left sidebar, paste both keys and click **Save keys**.
3. Click **Test connection**. You should see *Groq connected* and *Tavily connected*.
4. Keep the black window open while using the app.

Next time, only double-click `run.bat`.

> **Keep your keys private.** They are saved in a file named `.env`. Never share it, upload it to GitHub or show it in screenshots. Delete it before sending your project folder to anyone.

## Using the app

| Screen | What to do |
|---|---|
| Upload | Add your syllabus (PDF or typed), click Save syllabus, then add PDF notes (optional) |
| Ask Tutor | Choose a level and search mode, then ask |
| Summarise | Pick a topic or a page range |
| Quiz | Pick a topic, answer, and submit |
| My Progress | See mastery and the next recommended topic |

**Free limits:** Groq allows only a limited amount of text per minute (about 8,000 tokens per model when this was written). One action uses a large share of it, so leave about **one minute between actions** during your demo. The app may pause and retry by itself.

## Adding your syllabus
No syllabus is built in. On the **Upload** screen, either:
- upload the syllabus PDF, choose only your subject's pages, click **Extract topics**, check the list, then click **Save syllabus**; or
- type one unit per line, such as `Unit 1: first topic, second topic`, then click **Save syllabus**.

Extracted topics are kept only if their words appear in your PDF. Do this again after refreshing the page.

## Test before submitting
Ask these and write down the real results for your presentation.

| # | Question | Expected |
|---|---|---|
| 1-4 | Four questions answered in your notes | Correct, with page numbers |
| 5 | What is a variational autoencoder? | Correct, with sources |
| 6 | How are deepfakes detected? | Correct, with web links |
| 7 | What is hard attention? | Correct, with sources |
| 8 | What is the Zorblatt attention mechanism? | Refuses (made up) |
| 9 | Explain the Quibbleton transformer. | Refuses (made up) |
| 10 | Who won the 2090 Turing Award? | Refuses |

For each, open **Show evidence** and check that the quoted text really supports the point.

## How it works

1. **Notes search:** the PDF is split into chunks that remember their page. BM25 keyword search picks the best ones.
2. **Smart mode:** if the notes are missing or not detailed enough, Tavily searches the web.
3. **Draft:** `gpt-oss-120b` writes points using only those sources, citing each one.
4. **Fact check:** a point is shown only if its source exists, a second model (`gpt-oss-20b`) says the source supports it, the evidence quote is found in that source, and its numbers appear in the cited sources.
5. **Quiz check:** the second model answers each question without seeing the marked answer. Disagreements are dropped.
6. **Personalization:** mastery = 60% latest quiz score + 40% earlier mastery. Below 50% suggests Easy, 50-79% Medium, 80% or more Hard. The weakest topic under 60% is recommended first, otherwise the next untried topic in your syllabus.

### Files
| File | Purpose |
|---|---|
| `app.py` | Starts the app and menu |
| `views/` | The five screens |
| `tutor/sources.py` | PDF reading, note search, web search |
| `tutor/llm.py` | LLM calls through LangChain |
| `tutor/engine.py` | Answers, summaries, quizzes, advice |
| `tutor/verify.py` | Anti-hallucination checks |
| `tutor/progress.py` | Mastery and recommendations |
| `tutor/syllabus.py` | Reads the syllabus you provide |
| `tutor/config.py` | Models, limits and API keys |

## Viva questions
**Which LLM do you use?** The open-weight models gpt-oss-120b and gpt-oss-20b, hosted on Groq.

**Did you train a model?** No. We use pre-trained models with prompt engineering and RAG.

**What is RAG?** Retrieving relevant text first, then generating an answer from it.

**Why LangChain?** It provides the connection to Groq, the message format and the text splitter.

**Why BM25 and not a vector database?** It is simple, fast and needs no model download. It can miss different wording; semantic search is future scope.

**Can it still hallucinate?** Yes. The checks reduce it, but the checker can be wrong and so can a website.

**Is it explainable?** Each point shows its source and evidence, and each recommendation shows its reason.

## Limitations and future scope
- Syllabus, progress and uploaded notes reset when the browser tab is closed or refreshed (future: database and login).
- Scanned PDFs are not supported (future: OCR).
- Needs internet and depends on free service limits.
- Built for one user on one computer.

## Troubleshooting
| Problem | Fix |
|---|---|
| Python was not found | Repeat step 1 and tick "Add python.exe to PATH" |
| Setup fails while installing | Check internet, delete the `.venv` folder, run `setup.bat` again. Use Python 3.13 |
| Groq or Tavily rejects the key | Copy the key again with no spaces and save |
| Free AI limit reached | Wait one minute. If the daily limit is used up, wait until it resets |
| AI model is unavailable | See current models in the Groq console, copy `.env.example` lines for `MAIN_MODEL` and `CHECKER_MODEL` into `.env` and edit them |
| Page does not open | Open <http://localhost:8501> yourself |
| No selectable text | Use a text PDF, not a scan |
| Tutor often refuses | Reword the question or use *Notes + Web* |

## Optional: run the automated tests
These use a simulated AI, so they need no keys. They check the program logic, not the quality of real answers.

```
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest -q
```
