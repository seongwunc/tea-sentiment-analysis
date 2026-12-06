把词云、图表、交互页放在这个目录，看板会自动显示。

支持格式：
  .png .jpg .jpeg .webp .gif     图片（词云、matplotlib/seaborn 图）
  .html                          交互页（pyecharts、plotly 导出）
  .json                          plotly figure（fig.to_json()）
  .csv                           表格
  .md                            Markdown 结论

不想写 artifacts.json 也行：文件放进来就会按文件名显示。
想控制标题/说明/顺序，就在上一级 output/artifacts.json 里登记，例如：

{
  "module": "voice",
  "owner": "B",
  "updated_at": "2026-11-28",
  "items": [
    {"title": "整体词云", "type": "image", "file": "assets/wordcloud.png",
     "caption": "全部有效笔记"},
    {"title": "主题网络", "type": "html", "file": "assets/network.html",
     "height": 520},
    {"title": "情感趋势", "type": "plotly", "file": "assets/trend.json"},
    {"title": "主题表", "type": "table", "file": "assets/topics.csv"}
  ]
}
