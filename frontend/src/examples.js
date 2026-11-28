// Custom-code examples (no demo_id, so the backend turns the intent into checks).
export const EXAMPLES = {
  'ex:bubble': {
    label: 'Bubble sort off by one',
    intent: 'nums should end up sorted in ascending order.',
    code: `def bubble_sort(arr):
    n = len(arr)
    for i in range(n):
        for j in range(n - i - 2):
            if arr[j] > arr[j + 1]:
                arr[j], arr[j + 1] = arr[j + 1], arr[j]
    return arr

nums = [9, 7, 5, 3, 1]
bubble_sort(nums)
`,
  },
  'ex:linked': {
    label: 'Linked list loses a node',
    intent: 'Every node created must stay reachable from head.',
    code: `class ListNode:
    def __init__(self, val):
        self.val = val
        self.next = None

def insert_after_head(head, val):
    node = ListNode(val)
    head.next = node
    return head

head = ListNode(1)
head.next = ListNode(3)
head = insert_after_head(head, 2)
`,
  },
  'ex:total': {
    label: 'Sum skips first item',
    intent: 'result should be 15.',
    code: `def total(nums):
    s = 0
    for i in range(1, len(nums)):
        s += nums[i]
    return s

result = total([4, 5, 6])
`,
  },
}
