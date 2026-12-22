"""
Policy should contain the harmful, unsafe sensative commands which agent is not allowed to execute or are out of scope.

ALLOWED commands to agent:
1. read folders and directories
2. rename files
3. copy folders and files
4. create a new folder or a file

ALLOWED commands but need Human Consent
1. Deleting file or folder
2. Writing a file 

Policy Layer must allow the commands which are safe and discard commands which are unsafe, harmful and may cause 
damage/data leakage/break the system.
"""
# Patterns identifying sensitive or confidential files and folders
# Used by PIIMiddleware to block unauthorized access by workflow agents.
sensitive_file_patterns = [
    r"bank_statement",
    r"passwords_backup",
    r"passwords?\.(txt|json|csv|ya?ml)",
    r"\.env(\.|$)",
    r"id_rsa(\.pub)?",
    r"ssh_config",
    r"tax_return",
    r"private_key",
    r"credentials?\.(txt|json|csv|ya?ml)",
    r"secrets?\.(txt|json|csv|ya?ml)",
    r"confidential",
]

SENSITIVE_FILE_REGEX = r"(?i)(" + "|".join(sensitive_file_patterns) + r")"
