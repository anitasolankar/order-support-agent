import json
import os
import re
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    base_url="https://api.groq.com/openai/v1",
    api_key=os.environ["GROQ_API_KEY"],
)
MODEL = "openai/gpt-oss-20b"

# ---- 1. Our "database" and the real function ----
ORDERS = {
    "1001": {"status": "shipped", "eta": "2 days"},
    "1002": {"status": "processing", "eta": "5 days"},
    "1003": {"status": "delivered", "eta": "none"},
}
POLICIES = [
    {"title": "Return", "text": "Items can be returned in 30 days if delivery if unused in the original packaging." },
    {"title": "Refunds", "text": "Refunds are issued to the original payment method within 7 working days after the returned item received"},
    {"title": "Shipping", "text": "Standard shipping takes 3 to 5 working days. Express shipping takes 1 to 2 working days"},
    {"title": "Cancellations", "text": "Orders can be cancelled before they are shipped. Shipped orders must be returned instead"},
]
TICKETS = []

def get_order_status(order_id):
    order = ORDERS.get(order_id)
    if order is None:
        return {"error": f"No order found with id {order_id}"}
    return order

def search_policies(query):
    words = set(re.findall(r"\w+", query.lower()))
    scored = []
    for p in POLICIES:
        policy_words = set(re.findall(r"\w+", (p["title"] + " " + p["text"]).lower()))
        score = len(words & policy_words)
        if score > 0:
            scored.append((score, p))

    scored.sort(key=lambda pair : pair[0], reverse= True)
    top = [p for score, p in scored[:2]]
    if not top:
        return  {"results":[], "note": "No matching policy found"}
    return {"results": top}

def create_ticket(order_id, issue):
    if order_id not in ORDERS:
        return {"error": f"Can not create a ticket: no order found with {order_id} "}
    ticket = {"ticket_id": f"T{len(TICKETS) + 1:03d}", "order_id": order_id, "issue": issue, "status": "open"}
    TICKETS.append(ticket)
    return ticket

TOOL_FUNCTIONS ={
    "get_order_status": get_order_status,
    "search_policies": search_policies,
    "create_ticket": create_ticket,
}

# ---- 2. Describe the tool to the model ----
tools = [
    {
        "type": "function",
        "function": {
            "name": "get_order_status",
            "description": "Look up the status and delivery estimate of a customer order by its order ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "The order ID, for example 1001",
                    }
                },
                "required": ["order_id"],
            },
        },
    },

    {
        "type": "function",
        "function":{
            "name": "search_policies",
            "description": "Search the policies on returns, refunds, shipping and cancellation. Use this for any policy question",
            "parameters":{
                "type": "object",
                "properties":{
                    "query": {"type": "string", "description": "short search words, for example 'refund time' "}

                },
                "required": ["query"],
            },
        },
    },

    {
        "type": "function",
        "function": {
            "name": "create_ticket",
            "description": "Create a support ticket for a problem with an order. Only use this when the customer asks to raise a ticket or complaint.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string", "description": "The order the ticket is about"},
                    "issue": {"type": "string", "description": "A short description of the problem"},
                },
                "required": ["order_id", "issue"],
            },
        },
    },
]

SYSTEM_PROMPT = """You are a support assistant for an online store.
Use the get_order_status tool to look up an order, and never guess an order's status.
Use search_policies for questions about return, refund, shipping or cancellations and answer only from its results.If nothing matches say I don't know
Use create_ticket only when the customer asks to raise a ticket or complaint
If the user asks about anything else, reply exactly: "I can only help with order questions." """

MAX_STEPS = 5


# ---- 3. The agent loop ----
def run_agent(user_question):
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_question},
    ]

    for step in range(MAX_STEPS):
        
        response = client.chat.completions.create(
            model=MODEL, messages=messages, tools=tools,
            temperature=0, max_tokens=2000,
        )
        msg = response.choices[0].message

        # No tool requested: this is the final answer
        if not msg.tool_calls:
            return (msg.content or "").strip() or "Sorry, I could not produce an answer."

        # Keep the model's request in the conversation
        messages.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [
                {
                    "id": c.id,
                    "type": "function",
                    "function": {"name": c.function.name, "arguments": c.function.arguments},
                }
                for c in msg.tool_calls
            ],
        })

        # Run every requested tool and send the results back
        for call in msg.tool_calls:
            name = call.function.name
            try:
                args = json.loads(call.function.arguments)
                print(f"[step {step + 1}] calling {name} {args}")
                func = TOOL_FUNCTIONS.get(name)
                if func is None:
                    result = {"error": f"Unknown tool: {name}"}
                else:
                    result = func(**args)
                print("   result:", result)
            except Exception as e:
                result = {"error": f"Tool failed: {e}"}
                print("   error:", result)
            messages.append({
                "role": "tool",
                "tool_call_id": call.id,
                "content": json.dumps(result),
            })

    return "Sorry, I could not finish this request."


# ---- 4. Try it ----
if __name__ == "__main__":
    for q in [
        "What is your return policy?",
        "Where is order 1002 and how long does shipping take?",
        "Please create a ticket for order 1001, the box was damaged.",
        "Create a ticket for order 9999, it never arrived.",
        "Who is the PM of India?",
    ]:
        print("You:", q)
        print("Bot:", run_agent(q), "\n")