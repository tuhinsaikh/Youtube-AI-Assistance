import json
import os

log_path = r'C:\Users\Tuhin Saikh\.gemini\antigravity\brain\bbe97451-e246-47c4-86ea-90aeef447f42\.system_generated\logs\transcript_full.jsonl'
output_path = r'backend\graph.py.restored'

best_content = None

with open(log_path, 'r', encoding='utf-8') as f:
    for line in f:
        try:
            data = json.loads(line)
            # Check if this step contains tool calls
            if 'tool_calls' in data:
                for tc in data['tool_calls']:
                    # if there was an edit, we can grab the content if it was a replace file content that succeeded, 
                    # but wait, the easiest is to look at tool responses!
                    pass
            # Check if this is a tool response from view_file or run_command reading the file
            if data.get('type') == 'TOOL_RESPONSE' or 'output' in data.get('content', ''):
                content = data.get('content', '')
                if 'def collect_topics_node' in content and 'MOCK_RANKED_30_TOPICS' in content:
                    best_content = content
        except json.JSONDecodeError:
            continue

if best_content:
    print("Found content in transcript!")
    # If the content is embedded inside a response, we might need to extract the actual code
    # Usually the code is printed or returned. Let's save the raw match to inspect.
    with open('transcript_match.txt', 'w', encoding='utf-8') as out:
        out.write(best_content)
else:
    print("Not found.")
