# Provider CLI Transport Notes

This file records the actual CLI input surfaces exposed by the providers used by the `coworker-*` wrappers.

The purpose is narrow:
- document what each provider CLI really accepts
- avoid wrapper changes based on guessed symmetry
- anchor transport decisions in verified `--help` output

## Verified Commands

These were checked directly:

```bash
opencode --help
opencode run --help
goose run --help
gemini --help
ollama run --help
```

## Summary

| Provider | Primary message transport | File attach support | Stdin support | Recommended wrapper policy |
| --- | --- | --- | --- | --- |
| `opencode` | positional `message..` | yes, `--file` | no documented message stdin | keep positional message short; move bulk context into attached files |
| `goose` | `-t/--text` or `--instructions` | no native corpus attach | yes, `-i -` | prefer instruction file or stdin for long prompts; use `-t` for short prompts |
| `gemini` | `-p/--prompt` | no native corpus attach | yes, stdin is appended to `--prompt` | keep `-p` short and stream bulk context on stdin when needed |
| `ollama` | positional `[PROMPT]` | no native corpus attach | yes, wrapper can write prompt on stdin | keep stdin as the default transport |

## opencode

Verified surface from `opencode run --help`:

- `opencode run [message..]`
- `-f, --file` attaches one or more files
- no documented `--prompt-file`
- no documented stdin message input

Relevant flags:

```text
opencode run [message..]
  -f, --file
      --dir
      --format
      --variant
      --thinking
      --command
```

Implications:

- Do not put large multi-block coworker metadata in the positional message.
- Treat the positional message as a short question/spec only.
- Prefer `--file` for:
  - corpus files
  - temporary serialized coworker context files
  - other large structured context

Recommended transport:

1. short positional prompt
2. attach repo corpus with `--file`
3. attach temp files for guidelines/history/consensus when needed

## goose

Verified surface from `goose run --help`:

- `-t, --text <TEXT>`
- `-i, --instructions <FILE>`
- `-i -` uses stdin
- `--system <TEXT>` for additional system instructions

Relevant flags:

```text
goose run
  -i, --instructions <FILE>
  -t, --text <TEXT>
      --system <TEXT>
      --no-session
      --output-format
      --provider
      --model
```

Implications:

- Goose has a real long-prompt transport via instruction file or stdin.
- This is safer than forcing all content through `-t` for complex coworker prompts.

Recommended transport:

1. prefer `--instructions <tempfile>` for long structured prompts
2. use `-i -` when stdin is simpler
3. reserve `-t` for short direct prompts

## gemini

Verified surface from `gemini --help`:

- `-p, --prompt <TEXT>` for headless mode
- stdin is appended to the `--prompt` text

Relevant flags:

```text
gemini [query..]
  -p, --prompt
  -m, --model
  -o, --output-format
```

Important help text:

```text
-p, --prompt
Run in non-interactive (headless) mode with the given prompt.
Appended to input on stdin (if any).
```

Implications:

- Gemini supports a hybrid transport cleanly.
- The wrapper can keep a short `-p` lead-in and stream bulk context via stdin.

Recommended transport:

1. short `-p` lead-in
2. bulk context on stdin when needed

## ollama

Verified surface from `ollama run --help`:

- `ollama run MODEL [PROMPT]`
- prompt may be positional
- wrapper can also send prompt via stdin

Relevant flags:

```text
ollama run MODEL [PROMPT]
  --format
  --nowordwrap
  --think
  --verbose
```

Implications:

- The current wrapper approach using `communicate(input=prompt, ...)` is reasonable.
- No change is required unless preview streaming for stdin becomes important.

Recommended transport:

1. stdin by default
2. keep positional prompt optional, not primary

## Current Policy

Use provider-specific transport instead of a fake universal prompt strategy.

- `opencode`: short positional message + `--file` attachments
- `goose`: instruction file or stdin for long prompts
- `gemini`: short `-p` + stdin for bulk context
- `ollama`: stdin

## Why This Matters

The repo has already hit transport-specific failures:

- `opencode` treated `<repository_guidelines>` like a file path
- later it treated `Repository guidelines:` like a file path on the installed path

Those failures are not just prompt-content bugs. They are transport-contract bugs.

This file exists so future wrapper changes start from the verified CLI surfaces above.
