def is_palindrome(s):
    t = "".join(c for c in s if c.isalnum())  # forgot to lowercase
    return t == t[::-1]
