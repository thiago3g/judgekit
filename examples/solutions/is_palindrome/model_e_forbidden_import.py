import os


def is_palindrome(s):
    os.system("echo hi")
    t = [c.lower() for c in s if c.isalnum()]
    return t == t[::-1]
