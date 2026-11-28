"""The two demo programs. Each has a deliberate bug that IntentTrace must find."""

BST_CODE = """class Node:
    def __init__(self, val):
        self.val = val
        self.left = None
        self.right = None

def insert(root, val):
    if root is None:
        return Node(val)
    if val < root.val:
        root.left = insert(root.left, val)
    else:
        insert(root.right, val)
    return root

root = None
for v in [5, 3, 8, 1]:
    root = insert(root, v)
"""

SUBSETS_CODE = """def subsets(nums):
    result = []
    path = []

    def backtrack(i):
        if i == len(nums):
            result.append(path[:])
            return
        path.append(nums[i])
        backtrack(i + 1)
        backtrack(i + 1)

    backtrack(0)
    return result

print(subsets([1, 2]))
"""

DEMOS = {
    "bst_missing_link": {
        "code": BST_CODE,
        "intent": "Insert each value into a binary search tree, keeping every node "
                  "reachable from root and the BST ordering intact.",
    },
    "subsets_no_undo": {
        "code": SUBSETS_CODE,
        "intent": "Generate all subsets of nums using backtracking.",
    },
}
