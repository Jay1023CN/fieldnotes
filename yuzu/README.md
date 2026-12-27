# Yuzu 果子铺

[下载可独立运行的 index.html](https://raw.githubusercontent.com/Jay1023CN/fieldnotes/main/yuzu/index.html) · [查看源代码](index.html) · [查看定价与余量检查](check.cjs)

把网页另存为 `index.html`，用本地浏览器打开。两种礼盒共用一盘金柑挞，拿走几枚就空出几个位置。离线运行，价格和订单均为虚构演示，不接入真实店铺或支付。

![一小一大两盒共八枚，合计 92 元，盘内剩余四枚的示意图](counter.svg)

## 试试最后一枚

| 操作 | 小盒 | 大盒 | 盘中剩余 | 金额 |
| --- | ---: | ---: | ---: | ---: |
| 加一小盒 | 1 | 0 | 9 枚 | ¥36 |
| 加一大盒 | 1 | 1 | 4 枚 | ¥92 |
| 再加一小盒 | 2 | 1 | 1 枚 | ¥128 |
| 把一小盒换成大盒，还差一枚 | 2 | 1 | 1 枚 | ¥128 |
| 把大盒换成小盒 | 3 | 0 | 3 枚 | ¥108 |
| 加一小盒，预览取餐单 | 4 | 0 | 0 枚 | ¥144 |

## Keyboard check

Add one small box. Use Tab to reach its swap button and press Enter. The small box disappears from your basket. The quantity for the large box receives focus. If a swap would use more tarts than the tray holds, the original quantities and the focused button stay put. Escape returns from the preview to its trigger.

The included Node script exercises 63 transitions from the nine possible baskets. Run `node check.cjs` beside the HTML to check the order logic. No packages are needed. The diagram above shows the second step. The actual interface is in Chinese.

Original code, vector artwork, demo data and copy by Jay Fieldnotes with OpenAI Codex.
