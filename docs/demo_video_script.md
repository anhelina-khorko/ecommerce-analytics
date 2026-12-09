# Demo video script (about 2 minutes)

Screen recording of Power BI Desktop (`powerbi/report.pbix`) with a voice-over. Total spoken text: about 280 words.

| Time | On screen | Voice-over |
|---|---|---|
| 0:00-0:12 | README on GitHub, architecture diagram | "This is an end-to-end analysis of 100 thousand orders from Olist, a Brazilian marketplace: from raw CSV files in PostgreSQL to a Power BI report and a one-page memo." |
| 0:12-0:30 | `docs/data_quality_report.md`, then the terminal running `python scripts/run_checks.py` | "Before any chart, I ran 60 SQL quality checks. They found duplicate reviews, impossible dates and 260 thousand duplicate geolocation rows. Every issue is fixed in a staging layer and documented." |
| 0:30-0:50 | Power BI page 1, Executive overview. Hover the November 2017 peak to show the tooltip | "From January to August, 2018 revenue was 2.4 times that of 2017, driven by more orders, not bigger baskets. The tooltip shows the details of each month, here Black Friday 2017." |
| 0:50-1:15 | Page 2, Delivery and reviews. Point at the bar chart, then the state chart | "The key finding: on-time orders get 9 percent one- or two-star reviews, late orders 62 percent. A Mann-Whitney test confirms a large effect. Delays hit the North-East hardest, because most sellers ship from São Paulo." |
| 1:15-1:35 | Same page, complaint topics. Right-click a seller, Drill through, Seller detail | "An AI model classified 42 thousand Portuguese review texts by topic. After delivery, damaged or wrong items are the second complaint. Drill-through shows each seller's complaints and the review texts." |
| 1:35-1:45 | `notebooks/review_topics.ipynb`, confusion matrix | "I measured the model on 150 reviews I labeled by hand: 41 percent accuracy per review, good enough for shares, not for single reviews." |
| 1:45-1:55 | Excel for the web, Pivot report sheet, click a slicer | "Managers get an Excel report with pivot tables, slicers and XLOOKUP." |
| 1:55-2:05 | `docs/insights.md`, recommendations table | "My three recommendations: honest delivery estimates by route, shorter routes to the North-East, and a packing standard for sellers." |

**Recording tips:** 1920x1080, Power BI panes collapsed (View, Fit to page), cursor highlight on, no music under the voice.
