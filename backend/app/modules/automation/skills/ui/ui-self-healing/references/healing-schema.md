# ui-self-healing Output Schema

```json
{
  "status": "healed",
  "manual_review_required": true,
  "review_message": "脚本已自愈，待人工确认",
  "failure_reason": "Element not found: login button",
  "confidence_score": 0.86,
  "healed_script_content": "完整 Python 脚本内容",
  "locator_patches": [
    {
      "element_name": "login button",
      "old_selector": "#old-login",
      "new_selector": "page.getByRole('button', { name: 'Login' })",
      "reason": "The role locator is unique, visible, and action compatible."
    }
  ],
  "evidence": ["failed step", "page snapshot", "trace path"]
}
```

Allowed `status` values:

- `healed` - script was changed and requires manual review.
- `skipped` - no model/config/evidence was available or the script should not be changed.
- `failed` - self-healing attempted but could not produce a safe full script.

When `status` is `healed`, `healed_script_content` must contain the full updated script, not a diff fragment.
