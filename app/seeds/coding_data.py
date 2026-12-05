"""Coding problem bank. Each problem reads stdin and writes stdout.

`solution` is a reference answer used only by the test-suite to verify the test cases;
it is never stored in the database or sent to the browser.
`tests` is a list of (input, expected output, is_sample).
"""

PY_STARTER = "import sys\n\ndef solve():\n    data = sys.stdin.read().split()\n    # Write your solution here\n\n\nsolve()\n"
PY_LINES_STARTER = "import sys\n\ndef solve():\n    lines = sys.stdin.read().splitlines()\n    # Write your solution here\n\n\nsolve()\n"
JS_STARTER = "const lines = require('fs').readFileSync(0, 'utf8').split('\\n');\n\n// Write your solution here\n"

PROBLEMS = [
    {
        "slug": "sum-of-two-numbers", "title": "Sum of Two Numbers", "difficulty": "easy", "topic": "Basics",
        "statement": "Given two integers a and b, print their sum.",
        "input_format": "A single line containing two space-separated integers a and b.",
        "output_format": "Print a single integer: a + b.",
        "constraints": "-10^9 <= a, b <= 10^9",
        "solution": "a, b = map(int, input().split())\nprint(a + b)\n",
        "tests": [("3 5", "8", True), ("-4 10", "6", True), ("0 0", "0", False),
                  ("1000000000 1000000000", "2000000000", False), ("-7 -8", "-15", False)],
    },
    {
        "slug": "reverse-a-string", "title": "Reverse a String", "difficulty": "easy", "topic": "Strings",
        "statement": "Given a string s, print the string reversed.",
        "input_format": "A single line containing the string s (no spaces).",
        "output_format": "Print the reversed string.",
        "constraints": "1 <= length of s <= 10^5",
        "solution": "print(input().strip()[::-1])\n",
        "tests": [("hello", "olleh", True), ("PrepIQ", "QIperP", True), ("a", "a", False),
                  ("racecar", "racecar", False), ("12345", "54321", False)],
    },
    {
        "slug": "valid-palindrome", "title": "Valid Palindrome", "difficulty": "easy", "topic": "Strings",
        "statement": "A phrase is a palindrome if, after converting all letters to lowercase and removing every "
                     "character that is not a letter or digit, it reads the same forwards and backwards.\n\n"
                     "Given a line of text, print YES if it is a palindrome, otherwise print NO.",
        "input_format": "A single line of text (may contain spaces and punctuation).",
        "output_format": "Print YES or NO.",
        "constraints": "1 <= length of the line <= 10^5",
        "solution": "s = [c.lower() for c in input() if c.isalnum()]\nprint('YES' if s == s[::-1] else 'NO')\n",
        "tests": [("A man, a plan, a canal: Panama", "YES", True), ("hello", "NO", True),
                  ("No lemon, no melon", "YES", False), ("ab", "NO", False), ("a", "YES", False),
                  ("Was it a car or a cat I saw?", "YES", False)],
    },
    {
        "slug": "fizzbuzz", "title": "FizzBuzz", "difficulty": "easy", "topic": "Basics",
        "statement": "Print the numbers from 1 to n, one per line. For multiples of 3 print Fizz instead of the "
                     "number, for multiples of 5 print Buzz, and for multiples of both print FizzBuzz.",
        "input_format": "A single integer n.",
        "output_format": "n lines as described.",
        "constraints": "1 <= n <= 10^4",
        "solution": "n = int(input())\nfor i in range(1, n + 1):\n    print('FizzBuzz' if i % 15 == 0 else 'Fizz' if i % 3 == 0 else 'Buzz' if i % 5 == 0 else i)\n",
        "tests": [("5", "1\n2\nFizz\n4\nBuzz", True), ("1", "1", False), ("3", "1\n2\nFizz", False),
                  ("15", "1\n2\nFizz\n4\nBuzz\nFizz\n7\n8\nFizz\nBuzz\n11\nFizz\n13\n14\nFizzBuzz", False)],
    },
    {
        "slug": "binary-search", "title": "Binary Search", "difficulty": "easy", "topic": "Searching",
        "statement": "Given a sorted array of n distinct integers and a target value, print the 0-based index of "
                     "the target, or -1 if it is not present. Aim for O(log n) time.",
        "input_format": "The first line contains n and the target. The second line contains n sorted integers.",
        "output_format": "Print the index of the target, or -1.",
        "constraints": "1 <= n <= 10^5",
        "solution": "import bisect\nn, t = map(int, input().split())\na = list(map(int, input().split()))\ni = bisect.bisect_left(a, t)\nprint(i if i < n and a[i] == t else -1)\n",
        "tests": [("5 7\n1 3 5 7 9", "3", True), ("5 4\n1 3 5 7 9", "-1", True), ("1 1\n1", "0", False),
                  ("6 2\n2 4 6 8 10 12", "0", False), ("6 12\n2 4 6 8 10 12", "5", False), ("3 100\n1 2 3", "-1", False)],
    },
    {
        "slug": "climbing-stairs", "title": "Climbing Stairs", "difficulty": "easy", "topic": "Dynamic Programming",
        "statement": "You are climbing a staircase with n steps. Each move you can climb 1 or 2 steps. "
                     "In how many distinct ways can you reach the top?",
        "input_format": "A single integer n.",
        "output_format": "Print the number of distinct ways.",
        "constraints": "1 <= n <= 45",
        "solution": "n = int(input())\na, b = 1, 1\nfor _ in range(n):\n    a, b = b, a + b\nprint(a)\n",
        "tests": [("2", "2", True), ("3", "3", True), ("1", "1", False), ("5", "8", False), ("10", "89", False),
                  ("45", "1836311903", False)],
    },
    {
        "slug": "maximum-subarray", "title": "Maximum Subarray", "difficulty": "medium", "topic": "Arrays",
        "statement": "Given an array of n integers, find the contiguous subarray (containing at least one number) "
                     "with the largest sum and print that sum.",
        "input_format": "The first line contains n. The second line contains n space-separated integers.",
        "output_format": "Print the maximum subarray sum.",
        "constraints": "1 <= n <= 10^5, -10^4 <= each value <= 10^4",
        "solution": "input()\nbest = cur = None\nfor x in map(int, input().split()):\n    cur = x if cur is None or cur < 0 else cur + x\n    best = cur if best is None or cur > best else best\nprint(best)\n",
        "tests": [("9\n-2 1 -3 4 -1 2 1 -5 4", "6", True), ("1\n-5", "-5", False), ("5\n1 2 3 4 5", "15", False),
                  ("4\n-3 -1 -2 -4", "-1", False), ("6\n5 -9 6 -2 3 -1", "7", False)],
    },
    {
        "slug": "two-sum", "title": "Two Sum", "difficulty": "medium", "topic": "Hashing",
        "statement": "Given an array of n integers and a target, find the two different positions whose values add "
                     "up to the target. Exactly one such pair exists. Print the two 0-based indices in increasing order.",
        "input_format": "The first line contains n and the target. The second line contains n integers.",
        "output_format": "Print the two indices separated by a space.",
        "constraints": "2 <= n <= 10^5",
        "solution": "n, t = map(int, input().split())\nseen = {}\nfor i, x in enumerate(map(int, input().split())):\n    if t - x in seen:\n        print(seen[t - x], i)\n        break\n    seen[x] = i\n",
        "tests": [("4 9\n2 7 11 15", "0 1", True), ("3 6\n3 2 4", "1 2", True), ("2 6\n3 3", "0 1", False),
                  ("5 16\n1 5 3 7 9", "3 4", False), ("4 0\n-3 4 3 90", "0 2", False)],
    },
    {
        "slug": "valid-parentheses", "title": "Valid Parentheses", "difficulty": "medium", "topic": "Stack",
        "statement": "Given a string containing only the characters ( ) [ ] { }, determine whether it is valid. "
                     "A string is valid when every opening bracket is closed by the same type of bracket in the correct order.",
        "input_format": "A single line containing the bracket string.",
        "output_format": "Print YES if the string is valid, otherwise NO.",
        "constraints": "1 <= length <= 10^5",
        "solution": "pairs = {')': '(', ']': '[', '}': '{'}\nstack = []\nok = True\nfor c in input().strip():\n    if c in pairs:\n        if not stack or stack.pop() != pairs[c]:\n            ok = False\n            break\n    else:\n        stack.append(c)\nprint('YES' if ok and not stack else 'NO')\n",
        "tests": [("()[]{}", "YES", True), ("(]", "NO", True), ("([{}])", "YES", False), ("((", "NO", False),
                  ("){", "NO", False), ("{[()()]}", "YES", False)],
    },
    {
        "slug": "count-primes", "title": "Count Primes", "difficulty": "medium", "topic": "Math",
        "statement": "Given an integer n, print how many prime numbers are less than or equal to n.",
        "input_format": "A single integer n.",
        "output_format": "Print the count of primes <= n.",
        "constraints": "1 <= n <= 10^6",
        "solution": "n = int(input())\nsieve = bytearray([1]) * (n + 1)\nsieve[0:2] = b'\\x00\\x00'[: min(2, n + 1)]\ni = 2\nwhile i * i <= n:\n    if sieve[i]:\n        sieve[i * i :: i] = bytearray(len(range(i * i, n + 1, i)))\n    i += 1\nprint(sum(sieve))\n",
        "tests": [("10", "4", True), ("1", "0", False), ("2", "1", False), ("100", "25", False),
                  ("1000", "168", False), ("1000000", "78498", False)],
    },
    {
        "slug": "longest-unique-substring", "title": "Longest Substring Without Repeating Characters",
        "difficulty": "medium", "topic": "Sliding Window",
        "statement": "Given a string s, print the length of the longest substring that contains no repeated characters.",
        "input_format": "A single line containing the string s (no spaces).",
        "output_format": "Print the length of the longest such substring.",
        "constraints": "1 <= length of s <= 10^5",
        "solution": "s = input().strip()\nlast, start, best = {}, 0, 0\nfor i, c in enumerate(s):\n    if c in last and last[c] >= start:\n        start = last[c] + 1\n    last[c] = i\n    best = max(best, i - start + 1)\nprint(best)\n",
        "tests": [("abcabcbb", "3", True), ("bbbbb", "1", True), ("pwwkew", "3", False), ("abcdef", "6", False),
                  ("dvdf", "3", False), ("abba", "2", False)],
    },
    {
        "slug": "longest-increasing-subsequence", "title": "Longest Increasing Subsequence", "difficulty": "hard",
        "topic": "Dynamic Programming",
        "statement": "Given an array of n integers, print the length of the longest strictly increasing subsequence. "
                     "A subsequence keeps the original order but need not be contiguous.",
        "input_format": "The first line contains n. The second line contains n space-separated integers.",
        "output_format": "Print the length of the longest strictly increasing subsequence.",
        "constraints": "1 <= n <= 10^5 (an O(n log n) solution is expected for full marks)",
        "solution": "import bisect\ninput()\ntails = []\nfor x in map(int, input().split()):\n    i = bisect.bisect_left(tails, x)\n    if i == len(tails):\n        tails.append(x)\n    else:\n        tails[i] = x\nprint(len(tails))\n",
        "tests": [("8\n10 9 2 5 3 7 101 18", "4", True), ("6\n0 1 0 3 2 3", "4", False), ("5\n7 7 7 7 7", "1", False),
                  ("1\n42", "1", False), ("7\n1 2 3 4 5 6 7", "7", False)],
    },
    {
        "slug": "edit-distance", "title": "Edit Distance", "difficulty": "hard", "topic": "Dynamic Programming",
        "statement": "Given two words, print the minimum number of single-character operations (insert, delete or "
                     "replace) required to convert the first word into the second.",
        "input_format": "Two lines: the first word and the second word (lowercase letters).",
        "output_format": "Print the minimum number of operations.",
        "constraints": "1 <= length of each word <= 500",
        "solution": "a = input().strip()\nb = input().strip()\nprev = list(range(len(b) + 1))\nfor i, ca in enumerate(a, 1):\n    cur = [i]\n    for j, cb in enumerate(b, 1):\n        cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))\n    prev = cur\nprint(prev[-1])\n",
        "tests": [("horse\nros", "3", True), ("intention\nexecution", "5", False), ("abc\nabc", "0", False),
                  ("kitten\nsitting", "3", False), ("a\nb", "1", False)],
    },
]
