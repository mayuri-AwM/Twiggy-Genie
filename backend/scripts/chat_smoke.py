"""Run against a configured backend with Gemini. Creates one simulated order."""
import json
import sys
import httpx
import os

base = (sys.argv[1] if len(sys.argv)>1 else "http://localhost:8000") + "/api"
with httpx.Client(timeout=125) as client:
    session = client.post(base+"/eval/token", headers={"X-Eval-Key": os.environ["EVAL_API_KEY"]}, json=dict(city="Bengaluru",diet="veg",allergens=["peanut"],budget=500))
    session.raise_for_status()
    client.headers["Authorization"] = "Bearer " + session.json()["token"]
    cid = None
    for message in ["Find the Mysore Masala Dosa at R001, under 400 rupees. Show me the option.",
                    "Add one D0001 to my cart under 400 rupees and preview my order now.", "yes"]:
        response = client.post(base+"/chat/stream",json=dict(conversation_id=cid,message=message))
        response.raise_for_status()
        names=[]
        for line in response.text.splitlines():
            if line.startswith("data: "):
                e=json.loads(line[6:])
                cid=e.get("conversation_id",cid)
                if e["type"]=="tool_result":
                    names.append(e["name"])
                    assert "error" not in e["result"], e["name"]
                assert e["type"]!="error", f"Agent returned an error: {e.get('text')}"
        print("Turn tools:",names)
        count=len(client.get(base+"/orders").json()["orders"])
        assert count == (1 if message=="yes" else 0)
    print("Verified a three-turn live Gemini order with fresh confirmation.")
