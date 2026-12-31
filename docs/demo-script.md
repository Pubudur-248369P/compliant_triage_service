# Demo script (about 4 min 30 s)

Prepare first: train, approve and deploy; send one signed request to wake the endpoint; open the
tabs that you need. Hide your account ID.

| Time | Show | Say |
|---|---|---|
| 0:00 | README diagram | The problem, the two models, and that a person handles anything unsafe |
| 0:30 | Pipeline graph, then the registry version and approval note | The gate limits, and why fraud recall matters |
| 1:15 | `local_gate_demo.py` output | The weak model is refused, using the same gate code as the cloud |
| 1:40 | Deployment run ending in `VERIFIED` | A separate workflow; the live version is the approved one |
| 2:10 | Unsigned call, then signed `normal.json` | 403, then 201 with team, confidence and summary |
| 2:50 | `sensitive.json` | Name, NIC, phone, email and card are masked before any model sees them |
| 3:20 | `bedrock_down` call | Routing survives, no summary is invented, the case goes to review |
| 3:50 | `unsafe_output` screenshot | Text asking for a PIN never reaches staff |
| 4:10 | Decision note, rollback section | How to roll back and prove it |

`bedrock_down` and `unsafe_output` are simulated failures. Say so in the video.
