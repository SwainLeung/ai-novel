# language: zh-CN
功能: 候选稿版本归档契约

  @req:REQ-001 @test:test_archive_and_list_roundtrip
  场景: 归档两次后可列举且顺序稳定
    假如 第 7 章候选稿存在
    当 连续归档两个旧稿版本
    那么 列出 2 个版本且 archived_at 升序

  @req:REQ-002 @test:test_baseline_version_is_not_restorable
  场景: baseline 版本不可恢复
    假如 已生成 baseline 版本
    当 尝试恢复该 baseline
    那么 抛出 PermissionError

  @req:REQ-003 @test:test_compare_reports_added_paragraphs_and_boundary
  场景: 对比保持候选稿边界
    假如 存在一个 pre_edit 版本
    当 与当前稿对比
    那么 same 为 false 且 added_cn_chars 大于 0
    并且 candidate_only 为 true

  @req:REQ-001 @test:test_baseline_archive_is_listed_as_baseline
  场景: baseline 归档可被识别
    假如 第 7 章候选稿存在
    当 执行 baseline 归档
    那么 最后一个版本类型为 baseline

  @req:REQ-004 @test:test_list_skips_chapter_mismatch
  场景: 跨章节版本不得混入列表
    假如 第 7 章存在一个 frontmatter 标记为第 8 章的版本文件
    当 列出第 7 章版本
    那么 该版本不出现在结果中
