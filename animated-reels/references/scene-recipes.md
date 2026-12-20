# Scene recipes

Copy, then change the words. Each recipe is one scene object for `scenes`. Values in `[brackets]` are placeholders: a statistic goes in only with a verifiable source (see `script-guide.md`, "Facts").

## Openers
1. **Shock number**: `{"layout":"stat","text":"[X] percent of [group] [fact from your source].","data":{"value":"[X]","suffix":"%","label":"[short label]","icon":"alert"}}` (cite the source on screen or in the caption)
2. **Bold claim**: `{"layout":"hook","text":"Saving money is the wrong goal.","data":{"kicker":"Money","title":"Saving money is the wrong goal","icon":"coin"}}`
3. **Question**: `{"layout":"hook","text":"Why do rich people buy cheap cars?","data":{"title":"Why do rich people buy cheap cars?","icon":"search"}}`
4. **Result promise**: `{"layout":"icon","text":"I tried this for 30 days.","data":{"icon":"calendar","title":"30 days testing it","text":"here's what happened"}}`

## Explaining
5. **Three reasons**: `{"layout":"bullets","text":"Three reasons: price, speed and support.","data":{"title":"3 reasons","items":[{"text":"Price","cue":"price"},{"text":"Speed","cue":"speed"},{"text":"Support","cue":"support"}]}}`
6. **How-to**: `{"layout":"steps","text":"Open the app, tap settings, turn on alerts.","data":{"title":"How to do it","steps":[{"text":"Open the app","cue":"open"},{"text":"Tap settings","cue":"tap"},{"text":"Turn on alerts","cue":"turn"}]}}`
7. **One big idea**: `{"layout":"icon","text":"The secret is consistency.","data":{"icon":"bulb","title":"Consistency wins"}}`
8. **Warning**: `{"layout":"icon","text":"But be careful with fees.","data":{"icon":"alert","title":"Watch the fees","color":"#D9573B"}}`
9. **Definition**: `{"layout":"quote","text":"Compound interest is interest on interest.","data":{"text":"Interest on top of interest","author":"Compound interest"}}`

## Comparing
10. **Wrong vs right**: `{"layout":"compare","text":"Most people do this. Do this instead.","data":{"left":{"title":"Most people","items":["Buy on impulse"]},"right":{"title":"Do this","items":["Wait 48 hours"],"cue":"instead"}}}`
11. **Before / after**: `{"layout":"compare","text":"Before, two hours a day. After, ten minutes.","data":{"left":{"title":"Before","items":["2 hours a day"]},"right":{"title":"After","items":["10 minutes"],"cue":"after"}}}`
12. **Growth over time** (plain arithmetic: 50 × 52 weeks = 2,600, no source needed; check your own sums): `{"layout":"bars","text":"Fifty a week becomes two thousand six hundred in a year.","data":{"title":"$50 a week","bars":[{"label":"3 months","value":650,"display":"650"},{"label":"6 months","value":1300,"display":"1.3k"},{"label":"1 year","value":2600,"display":"2.6k","cue":"year"}]}}`
13. **Ranking**: bars with `display` set to "#1", "#2", "#3".

## Proof
14. **Big result**: `{"layout":"stat","text":"It saved me [amount] a month.","data":{"value":"[amount]","prefix":"$ ","label":"saved per month","icon":"coin"}}` (a real, checkable result only)
15. **Product / screenshot**: `{"layout":"image","text":"This is the app I use.","data":{"src":"app.png","caption":"The app I use"}}`
16. **Testimonial**: `{"layout":"quote","text":"A client told me: I finally know where my money goes.","data":{"text":"I finally know where my money goes","author":"Client"}}`

## Closers
17. **Follow**: `{"layout":"cta","text":"Follow for more tips like this.","data":{"title":"Want more tips?","button":"Follow","icon":"heart"}}`
18. **Save**: `{"layout":"cta","text":"Save this so you don't forget.","data":{"title":"Save this for later","button":"Save","icon":"star"}}`
19. **Comment keyword**: `{"layout":"cta","text":"Comment GUIDE and I'll send you the list.","data":{"title":"Comment GUIDE","button":"I'll send the list","icon":"chat"}}`
20. **Part 2**: `{"layout":"cta","text":"Part two tomorrow.","data":{"title":"Part 2 tomorrow","button":"Follow to see it","icon":"play"}}`

## Presenter overlays (style "presenter")
21. Topic headline: `{"layout":"title","text":"...","data":{"title":"3 apps in 30 days"}}`
22. Key point badge: `{"layout":"badge","text":"...","data":{"icon":"check","title":"Sorts expenses for you"}}`
23. Name / handle: `{"layout":"lower_third","text":"...","data":{"title":"@yourhandle","subtitle":"finance tips"}}`
24. Just captions: `{"layout":"none","text":"..."}`
25. Cutaway: any layout above (stat, bullets, bars…) shows full screen while the voice continues.
