# Optimized Learning

This project picks the next question to show a learner. A fine-tuned language model reads the learner's answer history and predicts, for each candidate question, whether they would answer it correctly. An MCP server on [Modal](https://modal.com) returns the candidate with the lowest predicted chance, through one tool, `select_hardest_question`.

The full documentation covers usage, the MCP server, retraining and the API reference. Build it with `make docs`, then open `docs/_build/html/index.html`.

## Deploy the server

You need a [Modal](https://modal.com) account, [`uv`](https://docs.astral.sh/uv/getting-started/installation/) and a Hugging Face token. Do this once.

1. Install the dependencies and log in to Modal:

   ```bash
   uv sync
   uv run modal setup
   ```

2. Store your Hugging Face token as a Modal secret. `read -s` hides the token as you paste it:

   ```bash
   read -s HF_TOKEN && export HF_TOKEN
   uv run modal secret create hf-token HF_TOKEN=$HF_TOKEN
   ```

   Also add a line `HF_TOKEN=` followed by the token to a `.env` file in the repo. The model download reads it from there.

3. Create a proxy token at <https://modal.com/settings/proxy-auth-tokens>. Put its Token ID and Token Secret in `.env` as `MODAL_ID` and `MODAL_SECRET`.

4. Replace the Modal workspace name `madisonbsperry` with yours in two places: `MODAL_URL` in `src/config.py` and `MCP_URL` in `src/client_script.py`.

5. Put the answer history in `data/data.jsonl`. The format is on the Usage page of the documentation.

6. Download the base model, train, and merge the adapter. These are Modal jobs on GPUs, and each can take a while. The server serves the merged model `final_seed42`, so it does not start until this has run:

   ```bash
   make run_modal_function FUNC=download_original_model
   make run_modal_function FUNC=final
   make run_modal_function FUNC=merge_adapter
   ```

7. Deploy, then run the tests. The first call after a quiet period takes about 90 seconds, because the GPU server has to start:

   ```bash
   make deploy_server
   make test
   ```

## Connect an agent

1. Get the server URL (the deployed `web` URL plus `/mcp`) and a proxy token, a Token ID and a Token Secret, from whoever deployed it.
2. Save the token in a private file in your home folder:

   ```bash
   touch ~/.optimized-learning.env && chmod 600 ~/.optimized-learning.env
   ```

   Open `~/.optimized-learning.env` in an editor and add two lines, with no quotes:

   ```
   MODAL_ID=your Token ID
   MODAL_SECRET=your Token Secret
   ```

3. Add the server to your MCP client. For [pi](https://github.com/earendil-works/pi), add this entry inside `mcpServers` in `~/.pi/agent/mcp.json`. If the file does not exist yet, create it with `{ "mcpServers": { ... } }` around the entry. The two header values are commands that read the token from your file, so the token never goes into the config or your shell profile:

   ```json
   "optimized-learning": {
     "url": "https://madisonbsperry--optimized-learning-web.us-east.modal.run/mcp",
     "headers": {
       "Modal-Key": "!sed -n 's/^MODAL_ID=//p' ~/.optimized-learning.env",
       "Modal-Secret": "!sed -n 's/^MODAL_SECRET=//p' ~/.optimized-learning.env"
     },
     "description": "Writes check questions and picks the hardest one for the user"
   }
   ```

   Run `pi mcp list`. It should show `optimized-learning: connected, 1 tool`. Other MCP clients work if they support streamable HTTP and custom headers, but the `!command` header form is specific to pi. Use your client's own way to send the `Modal-Key` and `Modal-Secret` headers.
4. Make sure `python3` is installed. The helper script that reads and writes the history log needs it, and nothing else.

After that, the agent reads the server's guide, saves the helper script as `~/.tutor/history_log.py` (it tells you first), writes three candidate questions after a piece of work, asks the one the server picks, and logs the answer to `~/.tutor/log.jsonl`. The MCP server page of the documentation has the details.

## Data and keys

- `data/` holds the answer history. Git ignores it, except `data/fake_data.jsonl`, which the tests read.
- The tests and `src/client_script.py` read `MODAL_ID` and `MODAL_SECRET` from `.env`. Downloading the base model needs `HF_TOKEN`. See the Usage page of the documentation.

## Contributing

### Set up your environment

Install `uv` using the instructions found here: <https://docs.astral.sh/uv/getting-started/installation/>

Then sync the project:

```bash
uv sync
```

### Common commands

```bash
make deploy_server   # deploy the vLLM server and the MCP server to Modal
make check_logs      # stream the logs of the deployed app
make stop            # stop the deployed app
make test            # run every test, including the ones that call the live server
make docs            # build the documentation
```

To work in a Jupyter notebook:

```bash
uv run --with jupyter jupyter lab
```

### Set up pre-commit (optional)

CI runs the project checks for every push and pull request. To run those checks before committing, install the hooks:

```bash
uvx prek install
```

### Run checks locally

```bash
uv run ruff check
uv run ruff format --check .
uv run pytest
```

Link to [presentation](https://docs.google.com/presentation/d/1MpiIJal-dwfmKAF26jdZdabGYOylkav6Q5r7y6z6rcE/edit?usp=sharing)