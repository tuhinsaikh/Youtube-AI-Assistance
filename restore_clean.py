import re

input_file = 'transcript_match.txt'
output_file = r'backend\graph.py'

lines_to_write = []
is_code = False

with open(input_file, 'r', encoding='utf-8') as f:
    for line in f:
        # Start reading when we see the first line number
        if line.startswith('1: '):
            is_code = True
        
        if is_code:
            # Stop if we hit the footer message
            if line.startswith('The above content shows'):
                break
            
            # Remove the line number prefix (e.g., "1: ", "10: ", "123: ")
            match = re.match(r'^\d+: (.*)', line)
            if match:
                lines_to_write.append(match.group(1) + '\n')
            else:
                lines_to_write.append('\n')

with open(output_file, 'w', encoding='utf-8') as f:
    f.writelines(lines_to_write)

print(f"Restored original backend/graph.py with {len(lines_to_write)} lines.")
