# Submission text

The text for the Agent Stack 48 submission form, one section per form field.
Numbers come from [TEST-RESULTS.md](TEST-RESULTS.md), which `make bench` writes.

## Title

Nyata: physics checks for solar kit claims

## Short description

Paste an off-grid solar kit listing. A model reads each claim, then code checks it against physics and your local sunlight and shows the math. 41 of 41 planted false claims caught, 0 false alarms on 30 real products. Agents call the same checks over MCP.

## Long description

I build the software for a small off-grid solar shop in Malaysia. Listings for off-grid solar kits often promise more than physics allows: a 300 W panel the size of a door mat, or a kit that says it will run an air conditioner all night. A buyer has no quick way to check before paying. A shopping agent that reads the same listing believes it.

Nyata does that one check. You paste a listing as text or screenshots and pick your town. A model pulls out each claim and shows the exact words or image region it came from. You correct anything it misread. Then the model stops deciding. 17 rules in plain code test each claim against limits that carry a published source: the best certified module efficiency, the energy a battery chemistry can hold per kilogram, the current a plug or cable can carry, and the sunlight at your location from two public datasets. Every verdict shows the formula with your numbers in it. Drag the claimed watts down and the verdict flips at the exact limit.

The person stays in charge. They confirm what was read and see the math behind each verdict. When a number is missing, Nyata drafts the question and they send it to the seller themselves.

Measured during the 48 hours: 30 real products from maker datasheets, 0 false alarms. 41 recreated listings with planted false claims: 41 caught from the answer-key values, 36 end to end from the model's own reading. Reading accuracy is 95.7% of fields (202 of 211). Every miss is listed in the repo. One read costs about USD 0.0004.

Other agents get the same checks as an MCP server with three read-only tools and as a plain HTTP API, with no account and no key. A shop or marketplace can call one endpoint before a listing goes live. A shopping agent adds one MCP URL and tests a kit before it recommends it.

Limits: Nyata judges what a listing says, not what is inside the box. A listing that hides its size and weight gets "unverifiable", not a pass.

## Event tracks

Specialized AI Agents; Tools & Toolkits for AI Agents; Human+Tech Week

## Technologies used

Claude, BoxLite, Model Context Protocol, FastAPI, Python

## Categories

Sustainability / Energy, E-commerce, Agents

## Links

- GitHub repository: https://github.com/aimanmalib/nyata
- Demo application platform: Other
- Demo application URL: https://nyata.sasateguh.com
- Slides: https://nyata.sasateguh.com/deck.pdf

## Additional information

Tracks: Specialized AI Agents, Tools & Toolkits for AI Agents, Human+Tech Week (Human+AI Collaboration & Trust).

How it works: a model reads the listing into claims, each with its evidence, and the buyer confirms them. Then 17 physics rules in plain code check the claims against limits that each carry a source link, plus the sunlight at the buyer's location from two public datasets, one from the European Commission and one from NASA. The model never decides a verdict; if its explanation has a number the rules did not produce, a fixed template replaces it.

Human+Tech Week: the need is a buyer who cannot test a kit's numbers before paying. The buyer keeps every decision. They confirm the reading and see the formula. Any question to the seller is theirs to send. Against the answer key, the checks caught 41 of 41 planted false claims, with 0 false alarms on 30 real products. Use takes one HTTP call for a shop or one MCP URL for an agent.

Video (191 s): https://youtu.be/1hT4I4uyTtA
MCP server for MCP clients (streamable HTTP; tools check_panel, check_battery, check_kit; setup command: https://nyata.sasateguh.com/#agents): https://nyata.sasateguh.com/mcp
HTTP API (POST JSON; curl example): https://nyata.sasateguh.com/#agents
Live preview on BoxLite Cloud: https://8000-d-5064374c786735624d384a57.proxy.boxlite.ai
Test results: https://github.com/aimanmalib/nyata/blob/main/docs/TEST-RESULTS.md

The idea and a written plan came before kickoff. Every commit is inside the build window.

Shopping agent test (claude-haiku-5-5, 46 tasks, same prompt in both arms): with the tools, a shopping agent recommended a kit with an impossible claim 0 of 30 times; without them, 0 of 30. On listings with a label error the rules flag, it picked one 0 of 8 times with the tools and 2 of 8 without.
