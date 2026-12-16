# Order Support Agent

A small support agent for a made-up online store. You type a question, and the model decides whether it needs to look something up, check an order, or raise a support ticket before it answers.

I built this to learn how tool calling works. The data is fake and lives inside the script, so there is no database or real store behind it.

## What it can do

The model has three tools:

`get_order_status`: looks up an order by its ID and returns the status and delivery estimate
`search_policies`: searches a short list of store policies (returns, refunds, shipping, cancellations)
`create_ticket`: creates a support ticket for an order, only when the customer asks for one

It will not answer anything outside orders and store policies. It replies with a fixed line instead.

## How it works

1. The question goes to the model along with a description of the three tools.
2. If the model wants a tool, it replies with the tool name and the inputs instead of an answer.
3. My code runs the matching Python function and sends the result back.
4. This repeats until the model replies with plain text, or until it hits 5 steps. The step limit is there so a confused model can't loop forever.

The model never sees my data directly. It only knows what the tools return.

## Run it

You need Python 3 and a free API key from [Groq](https://console.groq.com/keys).

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Copy `.env.example` to `.env` and put your key in it:

```
GROQ_API_KEY=your_key_here
```

Then run:

```powershell
python agent.py
```

It runs a few sample questions and prints each tool call as it happens. Edit the list at the bottom of `agent.py` to try your own.

## Example run

Some of the sample questions and what happened:

- "Please create a ticket for order 1001, the box was damaged." calls `create_ticket` once and returns ticket `1001`
- "Create a ticket for order 9999, it never arrived." the tool returns an error, and the bot tells the user that order doesn't exist
- "Who is the PM of India?" no tool is used, and the bot says it can only help with order and policy questions

## Problems I ran into

- **Every tool call went to the wrong function.** My first loop always called `get_order_status`, so `create_ticket` failed and the model kept retrying until it ran out of steps. I fixed it by keeping a dictionary that maps each tool name to its function.
- **The ticket was created but the bot said it couldn't help.** I had an old system prompt that only allowed order lookups. The action had already happened, so the user was told the opposite of what occurred. I updated the prompt and now check the final message against what the tool did.
- **The policy search found nothing for "return policy".** My search matched exact words, and the policies say "returns" and "returned". The model answered "I don't know", which was correct for an empty result. I changed the search to compare the start of each word.
- **Old code kept overriding new code.** I had pasted a second copy of a function into the same file, and Python uses the last definition. Now I check that each name appears once.

## Limits

- The data is fake, and tickets are stored in a list in memory, so they disappear when the script stops
- The policy search is simple keyword matching. Searching by meaning with embeddings would be better, and I did that in my [PDF chatbot project](https://github.com/anitasolankar/ask-my-pdf-rag)
- I only tested it by hand with about five questions. I have not built a scored test set for this one yet
- `create_ticket` does not ask the customer to confirm first, which a real system should
- The model is `openai/gpt-oss-20b` on Groq's free tier, so it is subject to rate limits and sometimes returns empty replies

## Next steps

- Add a test set and score it, like I did for the PDF bot
- Replace the keyword search with embeddings
- Ask for confirmation before creating a ticket
- Put it behind a small API with FastAPI


## Files

```
agent.py           the agent: tools, system prompt and the loop
requirements.txt   Python packages
.env.example       shows what goes in your .env
```
