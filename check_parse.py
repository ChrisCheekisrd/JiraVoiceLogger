import re

text = "I worked on ISRD's 1476 from 830 to 9 AM I continued removing Arvind from JIRA fields"
text = text.lower()

# Add a pre-processing step to pull generic apostrophe-s off of potential keys
print("BEFORE PRE-PROCESS:", text)

# We want to replace "isrd's" with "isrd" before normalization kicks in so we don't end up matching "isrds-1476"
text = re.sub(r"\b([a-zA-Z]{2,5})'s\b", r"\1", text)
print("AFTER PRE-PROCESS:", text)

word_to_num = {'zero': '0', 'one': '1', 'two': '2', 'three': '3', 'tree': '3', 'four': '4', 'for': '4', 'five': '5', 'six': '6', 'seven': '7', 'eight': '8', 'nine': '9'}
words = text.split()
converted_words = []
for word in words:
    clean_word = word.strip(',.')
    if clean_word in word_to_num:
        converted_words.append(word_to_num[clean_word])
    else:
        converted_words.append(word)

normalized_text = " ".join(converted_words)
print("AFTER WORD MAP:", normalized_text)
normalized_text = re.sub(r'(?<=\b\d)\s+(?=\d\b)', '', normalized_text)
print("AFTER SPACE STRIP:", normalized_text)

time_match = re.search(r'\bfrom\s+(\d{1,2}(?::\d{2})?\s*(?:a\.?m\.?|p\.?m\.?|o\'clock)?)\s+(?:to|till|until|-)\s+(\d{1,2}(?::\d{2})?\s*(?:a\.?m\.?|p\.?m\.?|o\'clock)?)\b\.?', normalized_text)
print("TIME MATCH:", time_match)

ticket_matches = re.findall(r'\b(?!(?:from|till|until|to|am|pm|\band\b)\b)([a-zA-Z]{2,5}[\s\-]*\d+)\b', normalized_text)
print("TICKET MATCHES 1:", ticket_matches)

if not ticket_matches:
    ticket_matches = re.findall(r'(?:ticket|jira)\s+([a-zA-Z]*[\s\-]*\d+|\d+)', normalized_text)
print("FINAL TICKETS:", ticket_matches)

tickets_list = []
if ticket_matches:
    for t in ticket_matches:
        t_clean = t.replace(' ', '-').upper()
        if t_clean.isdigit(): t_clean = f"JIRA-{t_clean}"
        tickets_list.append(t_clean)
else:
    tickets_list = ['UNKNOWN']
print("TICKET LIST:", tickets_list)
