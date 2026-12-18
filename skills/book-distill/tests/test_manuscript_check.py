import unittest
from types import SimpleNamespace

from scripts.manuscript_check import find_issues


DEFAULTS = SimpleNamespace(first_max=16, min_words=0, max_words=10000,
                           quote_max=20, long_sentence=200, map=[], total=0)


class ManuscriptCheckTests(unittest.TestCase):
    def test_blockquote_body_is_not_discarded(self):
        text = "### 口播正文\n> 你今年三十岁。\n> 公司突然通知你停工。\n\n> 你会怎么处理？评论区说说你。\n#### 发布元信息\n标题：测试"
        issues = find_issues(text, "sample.md", DEFAULTS)
        self.assertFalse(any(issue["item"] == "正文为空" for issue in issues))
        self.assertFalse(any(issue["item"] == "首句缺失" for issue in issues))

    def test_plain_markdown_paragraphs_are_supported(self):
        text = "### 口播正文\n你今年三十岁。\n\n公司突然通知你停工。\n\n你会怎么处理？评论区说说你。\n#### 发布元信息"
        issues = find_issues(text, "sample.md", DEFAULTS)
        self.assertFalse(any(issue["item"] == "正文为空" for issue in issues))

    def test_rhetorical_question_needs_cta_review(self):
        text = "### 口播正文\n你今年三十岁。\n\n这到底意味着什么？\n#### 发布元信息"
        issues = find_issues(text, "sample.md", DEFAULTS)
        self.assertTrue(any(issue["item"] in ("缺结尾CTA", "CTA需人工确认") for issue in issues))

    def test_ascii_quotes_are_counted(self):
        text = '### 口播正文\n你今年三十岁。\n\n"这是一段足够长的直接引用内容"，然后继续解释。\n\n你会怎么处理？评论区说说你。\n#### 发布元信息'
        opt = SimpleNamespace(**{**DEFAULTS.__dict__, "quote_max": 10})
        issues = find_issues(text, "sample.md", opt)
        self.assertTrue(any(issue["item"] == "引用密度超标" for issue in issues))

    def test_sensitive_mapping_scans_metadata_but_not_audit_notes(self):
        text = "### 口播正文\n这是一段正文。\n\n你会怎么处理？评论区说说你。\n#### 发布元信息\n标题：日本经济\n## 审计备注\n日本一词仅在审计说明中出现"
        opt = SimpleNamespace(**{**DEFAULTS.__dict__, "map": [("日本", "小日子")]})
        issues = find_issues(text, "sample.md", opt)
        mapping_issues = [issue for issue in issues if issue["item"] == "敏感词残留"]
        self.assertEqual(len(mapping_issues), 1)

    def test_broad_phrase_is_not_hard_banned(self):
        text = "### 口播正文\n你看到的这才是关键。\n\n你会怎么处理？评论区说说你。\n#### 发布元信息"
        issues = find_issues(text, "sample.md", DEFAULTS)
        self.assertFalse(any(issue["item"] == "爹味框架词" for issue in issues))


if __name__ == "__main__":
    unittest.main()
