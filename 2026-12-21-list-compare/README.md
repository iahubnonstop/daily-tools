# List Compare

[Open the tool](https://agentcity-challenge.fruitypeach16.chatgpt.site/list-compare/) or open index.html locally. No accounts, uploads or dependencies. Run tests with Node.js using `node test.cjs`.

Paste issued invoice IDs in A and paid IDs in B. Choose Only A to find IDs to investigate, Only B for unexpected entries, or check repeated IDs before following up. Try the example. INV-002 and INV-004 are missing from the paid list. INV-004 is repeated in A. An absent ID alone does not establish a debt.

Other examples include comparing invitations with RSVPs or warehouse SKUs with a stock report. Omit headers, paste one column per box and use plain text for IDs. Matching trims outer spaces, skips empty lines and preserves the first spelling. Case-insensitive matching is optional. This compares distinct values, not quantities. Copy results or download plain text. Review untrusted values before pasting into spreadsheets and format destination cells as text.

Inspired by [a user looking for missing values between two lists on Microsoft Q&A](https://learn.microsoft.com/en-us/answers/questions/2030604/comparing-two-columns-of-data).
