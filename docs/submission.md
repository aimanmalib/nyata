# Submission text

The text for the Agent Stack 48 submission form, one section per form field.
Numbers come from [TEST-RESULTS.md](TEST-RESULTS.md), which `make bench` writes.

## Title

Nyata: physics checks for solar kit claims

## Short description

Paste an off-grid solar kit listing. Nyata reads every claim, then code checks it against physics and the sunlight where you live. Each verdict shows its math. Other agents can call the same checks as tools.

## Long description

I build the software for a small off-grid solar shop in Malaysia. Listings for off-grid solar kits often promise more than physics allows: a panel rated far above what its size can produce, a battery too light for its stated capacity, a kit that says it will run an air conditioner all night.

Nyata is an agent for that one job. You paste a listing as text or screenshots and pick where you live. A model reads the listing and pulls out each claim, with the exact words or image region it came from. You can correct anything it misread. Then the model stops deciding. A rule engine in plain code checks each claim against limits that do not depend on opinion: the best certified solar module efficiency, the energy a battery chemistry can hold per kilogram, the current a plug or cable can carry, and the sunlight at your location from two public datasets. Each claim comes back as possible, impossible, inconsistent, unsupported or unverifiable, with the formula and the numbers filled in. When something cannot be checked, Nyata drafts the question to send the seller.

Measured during the 48 hours: 30 real products from manufacturer datasheets, 0 false alarms. 41 recreated listings with planted false claims, 41 caught from the answer-key values and 36 end to end from the model's own reading; every miss is listed in the repo. Reading accuracy on listing text and images: 95.7% of fields (202 of 211).

The same checks are open to other agents as an MCP server and a plain HTTP API, so a shopping agent can test a product before it recommends it. The demo needs no account. The sliders work without any model: drag a claimed wattage up and the verdict flips at the physical limit.

Honest limits: Nyata judges what a listing says, not what is inside the box. A listing that hides its size and weight gets "unverifiable", not a pass.

Built during Agent Stack 48. The idea and a written plan were prepared before kickoff; all code, tests, data and design were made inside the window.

## Event tracks

Specialized AI Agents. Tools & Toolkits for AI Agents as well, if the form takes more than one track.

## Technologies used

Claude, Model Context Protocol, FastAPI, Python

## Categories

Sustainability / Energy, E-commerce, Agents

## Links

- GitHub repository: https://github.com/aimanmalib/nyata
- Demo application platform: Other
- Demo application URL: https://nyata.sasateguh.com
- Slides: https://nyata.sasateguh.com/deck.pdf

## Additional information

A model reads the listing into claims, each with its evidence, and the buyer confirms them. Then 17 physics rules in plain code check the claims against limits that each carry a source link, plus the sunlight at the buyer's location from two public datasets, one from the European Commission and one from NASA. The model never decides a verdict; if its explanation has a number the rules did not produce, a fixed template replaces it.

Video (191 s): https://youtu.be/1hT4I4uyTtA

MCP server (streamable HTTP, tools check_panel, check_battery, check_kit): https://nyata.sasateguh.com/mcp

HTTP API: https://nyata.sasateguh.com/api/check/kit

Test results: https://github.com/aimanmalib/nyata/blob/main/docs/TEST-RESULTS.md
