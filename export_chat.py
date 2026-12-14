"""
Script to export the conversation transcript into a beautiful, readable HTML and Markdown file.
"""

import json
import os
import re

transcript_path = r"C:\Users\SDS\.gemini\antigravity\brain\7443e586-cd4c-42ac-82aa-605e1c527e94\.system_generated\logs\transcript.jsonl"
output_md = "PROJECT_CHAT_TRANSCRIPT.md"
output_html = "PROJECT_CHAT_TRANSCRIPT.html"

messages = []

if os.path.exists(transcript_path):
    with open(transcript_path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
                step_type = entry.get("type")
                source = entry.get("source")
                content = entry.get("content", "")

                if step_type == "USER_INPUT" and source == "USER_EXPLICIT":
                    # Remove <USER_REQUEST> tags if present
                    clean_text = re.sub(r"</?USER_REQUEST>", "", content).strip()
                    messages.append({"role": "User", "text": clean_text})
                elif step_type == "PLANNER_RESPONSE" and source == "MODEL":
                    # Model response
                    if content and not content.startswith("Thinking Process:"):
                        # If the last message was also assistant, combine or replace if it was a tool-progress msg
                        if messages and messages[-1]["role"] == "Assistant":
                            # Check if previous was short progress message
                            if len(messages[-1]["text"]) < 250 and len(content) > 300:
                                messages[-1]["text"] = content
                            elif len(content) > len(messages[-1]["text"]):
                                messages[-1]["text"] = content
                        else:
                            messages.append({"role": "Assistant", "text": content})
            except Exception:
                continue

# Write Markdown
with open(output_md, "w", encoding="utf-8") as f:
    f.write("# ForestGuard AI — Project Development Chat Transcript\n\n")
    f.write("*Full discussion, system architecture, remote-sensing pipeline, and faculty presentation guide.*\n\n---\n\n")
    for msg in messages:
        if msg["role"] == "User":
            f.write(f"### 👤 User\n\n```text\n{msg['text']}\n```\n\n")
        else:
            f.write(f"### 🌲 ForestGuard Assistant\n\n{msg['text']}\n\n---\n\n")

print(f"Exported Markdown transcript with {len(messages)} turns to {output_md}")

# Write HTML
html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>ForestGuard AI - Project Chat Transcript</title>
<style>
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    line-height: 1.6;
    color: #1e293b;
    background-color: #f8fafc;
    margin: 0;
    padding: 24px;
  }}
  .container {{
    max-width: 900px;
    margin: 0 auto;
    background: #ffffff;
    border-radius: 12px;
    box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06);
    padding: 36px 48px;
  }}
  h1 {{
    color: #166534;
    border-bottom: 2px solid #e2e8f0;
    padding-bottom: 12px;
  }}
  .msg {{
    margin: 24px 0;
    padding: 16px 20px;
    border-radius: 8px;
  }}
  .user {{
    background-color: #f1f5f9;
    border-left: 5px solid #0284c7;
  }}
  .assistant {{
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-left: 5px solid #16a34a;
  }}
  .role {{
    font-weight: 700;
    font-size: 13px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    margin-bottom: 8px;
  }}
  .user-role {{ color: #0284c7; }}
  .assistant-role {{ color: #16a34a; }}
  pre {{
    background: #0f172a;
    color: #f8fafc;
    padding: 12px 16px;
    border-radius: 6px;
    overflow-x: auto;
    font-size: 13px;
  }}
  code {{
    font-family: Consolas, Monaco, monospace;
    background: #e2e8f0;
    padding: 2px 6px;
    border-radius: 4px;
    font-size: 13px;
  }}
  pre code {{
    background: transparent;
    padding: 0;
  }}
  table {{
    border-collapse: collapse;
    width: 100%;
    margin: 16px 0;
  }}
  th, td {{
    border: 1px solid #cbd5e1;
    padding: 8px 12px;
    text-align: left;
    font-size: 13px;
  }}
  th {{
    background-color: #f1f5f9;
  }}
</style>
</head>
<body>
<div class="container">
  <h1>🌲 ForestGuard AI — Project Development Chat Transcript</h1>
  <p><em>Shared discussion, system architecture, remote-sensing algorithms, and faculty presentation guide.</em></p>
  <hr>
"""

for msg in messages:
    role = msg["role"]
    role_class = "user-role" if role == "User" else "assistant-role"
    box_class = "user" if role == "User" else "assistant"
    # Basic markdown to html replacement for common tags
    content_escaped = msg["text"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    # Convert newlines to breaks or paragraphs
    formatted = "<br>".join(content_escaped.split("\n"))
    html_content += f"""
    <div class="msg {box_class}">
      <div class="role {role_class}">{role}</div>
      <div>{formatted}</div>
    </div>
    """

html_content += """
</div>
</body>
</html>
"""

with open(output_html, "w", encoding="utf-8") as f:
    f.write(html_content)

print(f"Exported HTML transcript to {output_html}")
