# Refreshing today's news block (watchdog step)
If /home/user/gold-desk/news_today.json is missing or its "date" is not today's London date:
1. If /home/user/gold-desk/news_week.json has today's date under "events", write
   {"date": "YYYY-MM-DD", "events": <that list>} to news_today.json. Done.
2. Otherwise (new week, or the file is missing) load the week from Forex Factory through Firecrawl:
   mcp__Firecrawl__alexandria_library_read with calls
   [{"provider": "forexfactory-com", "capability": "economic-calendar/list_events",
     "options": {"currencies": ["USD"], "date": "<today YYYY-MM-DD>", "impacts": ["high"], "view": "week"}}]
   (about 5 Firecrawl credits). Use each event's datetime_utc converted to London time (GMT in winter, BST in summer),
   write news_week.json {"week_start", "source", "events": {"YYYY-MM-DD": [["HH:MM", "name"], ...], ...}} for every
   weekday of that week (empty lists where none), then write news_today.json from it.
auto_scan.py no longer blocks entries around news (4 Dec 2026, Woody: "Don't let it block anything"); it adds a
news warning to setups within 15 min either side. FMP has no economic calendar on this plan, so do not use it.
If the calendar cannot be read, do not write the file (setups then carry "News calendar not checked").

Daily swing check (SWING.md): SWITCHED OFF 23 Nov 2026 (Woody: "Delete all of them"). Do not run it.
