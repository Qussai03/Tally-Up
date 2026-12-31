# Financial Tracker

Financial Tracker turns your bank statements into a clear picture of where your money goes.
See your spending by category, your income by source, and what you spent, earned and saved
in any week, month or year. Everything runs on your own computer, and your statements are
never uploaded anywhere.

## Supported banks and cards

- Chase
- Capital One
- American Express

## How to use it

1. **Pick your banks.** The first time you open the app, click the banks and cards you use.
   You can change them later under **Your banks** in the sidebar.
2. **Download your transactions as CSV** from each bank's website (look for *Download
   activity*). Any date range works, and overlapping downloads are fine because duplicates
   are removed. For American Express, choose the detailed export.
3. **Upload them** in the sidebar. Each file is recognized and filed automatically.
4. **Tag new merchants once.** Choose a category for each store you haven't seen before. The
   app remembers your answers and never guesses a category for you.
5. **Explore.** Choose a period, switch between accounts, hover over the charts, and browse
   your transactions.
6. **Each month**, the sidebar tells you which dates to download next.

Good to know: paying off a credit card isn't counted as spending, refunds lower spending in
their category, and card purchases count on the day you swipe.

## How to run it

### On a Mac

1. Install [Python 3.11+](https://www.python.org/downloads/).
2. Open **Terminal** and paste the command below. If your Mac offers to install developer
   tools, click **Install**, then paste the command again.

   ```bash
   git clone https://github.com/Qussai03/My-Financial-Tracker.git ~/"Financial Tracker" && open ~/"Financial Tracker"
   ```

3. In the folder that opens, double-click **Start Financial Tracker**. The first start takes a
   minute or two to set up, then the app opens in your browser. Keep the Terminal window open
   while you use it; close it to stop the app.

From then on, double-click **Start Financial Tracker** whenever you want to use the app.
**Updates:** when a new version is out, it shows what's new and asks before installing it.
Updates never touch your statements, tags or settings.

### On Windows or Linux

Install Python 3.11+ and git, then run these once:

```bash
git clone https://github.com/Qussai03/My-Financial-Tracker.git financial-tracker
cd financial-tracker
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
```

Start the app from the `financial-tracker` folder with
`./.venv/bin/streamlit run src/app.py --server.address localhost --browser.gatherUsageStats false`
(those two options keep it on your computer and turn off Streamlit's usage stats). On Windows,
use `py` for `python3`, and `.venv\Scripts\` for `./.venv/bin/`. To update, run `git pull`.

**Prefer the terminal?** Put your CSVs in `statements/` and run `./.venv/bin/python src/main.py`.
It prints the same summary and saves charts to `charts/`. Add `--help` to see every option.
