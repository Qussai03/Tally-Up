# Financial Tracker

Financial Tracker turns your bank statements into a clear picture of where your money goes.
See your spending by category, your income by source, and what you spent, earned and saved
in any week, month or year. Everything runs on your own computer, and your statements are
never uploaded anywhere.

## Supported banks and cards

| Institution | Account type | Notes |
| --- | --- | --- |
| Chase | Checking | |
| Capital One | Credit card | Includes Discover cards moved to Capital One |
| American Express | Credit card | Use the detailed CSV export |

## How to use it

1. **Pick your banks.** The first time you open the app, click the banks and cards you use.
   You can change them later under **Your banks** in the sidebar.
2. **Download your transactions as CSV** from each bank's website (look for *Download
   activity*). Any date range works, and overlapping downloads are fine because duplicates
   are removed.
3. **Upload them** in the sidebar. Each file is recognized and filed automatically.
4. **Tag new merchants once.** Choose a category for each store you haven't seen before. The
   app remembers your answers and never guesses a category for you.
5. **Explore.** Choose a period, switch between accounts, hover over the charts, and browse
   your transactions.
6. **Each month**, the sidebar tells you which dates to download next.

Good to know: paying off a credit card isn't counted as spending, refunds lower spending in
their category, and card purchases count on the day you swipe.

## How to run it

You need [Python 3.11+](https://www.python.org/downloads/). Run these commands once, from a
terminal:

```bash
git clone https://github.com/Qussai03/My-Financial-Tracker.git financial-tracker
cd financial-tracker
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
```

Then, from the `financial-tracker` folder, start the app whenever you want to use it:

```bash
./.venv/bin/streamlit run src/app.py
```

It opens in your browser. Press `Ctrl+C` in the terminal to stop it.

**Prefer the terminal?** Put your CSVs in `statements/` and run `./.venv/bin/python src/main.py`.
It asks you to tag new merchants, prints the same summary, and saves charts to `charts/`. Add
`--help` to see every option.

**Windows:** use `py -m venv .venv`, and `.venv\Scripts\python` (or `.venv\Scripts\streamlit`)
in place of `./.venv/bin/python`.

**Privacy:** Streamlit lets other devices on your network open the app and sends Streamlit
anonymous usage stats. To keep the app on this computer and turn the stats off, add
`--server.address localhost --browser.gatherUsageStats false` to the run command.
