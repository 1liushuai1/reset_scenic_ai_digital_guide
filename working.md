# 待办事项

## 功能增强

### P3 - 情感系统完善（多模态情感分析）🔧 进行中

#### 架构现状
```
语音输入 → voice_emotion.py (librosa声学特征+规则 → positive/negative/neutral)
文本输入 → analyze_sentiment() (LLM qwen-plus → happy/sad/angry/... 11种)
          ↓
     融合逻辑 (_independent_stream_generator)
          ↓
     SSE → 前端 setModelEmotion() → Live2D 表情
```

#### Q3-2: SSE收到情感后未实时驱动Live2D表情 ⏳
- **根因**: `index.html:3097-3101` 收到 `type:"emotion"` 后只存 `currentEmotion` 变量，不调 `setModelEmotion()`
- **影响**: 表情延迟到 `speak()` 调用时（2822行）才生效，中间几秒无表情反应
- **修复**: 3099行加 `setModelEmotion(currentEmotion);` (+1行)
- **文件**: `digital_human/templates/index.html`

#### Q3-1: 情感标签体系不统一导致融合逻辑失效 ⏳
- **根因**: 语音输出 positive/negative/neutral(3种)，文本输出 happy/sad/angry/...(11种)，`views.py:273` 做 `ve_emo == tx_emo` 永远不会相等
- **影响**: 融合的"一致增强"分支永远不触发，每次走冲突/中性分支
- **修复**: views.py 新增 `VOICE_TO_TEXT_EMOTION` 映射表 + 重写融合逻辑(~25行)
- **文件**: `backend/apps/chat/views.py`

#### Q3-3: 语音情感从手写规则升级为emotion2vec模型 ⏳
- **当前**: voice_emotion.py 用 librosa + if-else 规则（响度>xx→兴奋）
- **目标**: 替换为 ModelScope `iic/emotion2vec_plus_large` 模型推理
- **收益**: 语音侧也变成AI模型，配合DeepSeek文本情感=双模型多模态融合，评分拉满
- **文件**: `digital_human/voice_emotion.py`, `digital_human/requirements.txt`

#### 表情映射缺陷（记忆: emotion_expression_gaps.md）
- 3个BUG: March7th(neutral→8越界), ren_pro_zh(confused→5越界), tsumiki(Smile不存在)
- 4个模型无表情: Hiyori/pachan/miara/kei

---

## 长期重构（低优先级）

### R1 - 浅色/深色版代码重复
- 当前问题：6对文件 ~80%代码重复，改一处要改两处
- 目标：用 CSS 变量或主题 Provider 统一
- 涉及：`AdminLayout*.vue`、`DashboardView*.vue`、`KnowledgeManage*.vue`、`DigitalHumanManage*.vue`、`ReportView*.vue`
- 备注：风险高收益低，比赛阶段不推荐动

---

## 已完成（2026-06-09）

| # | 事项 | 提交 |
|---|------|------|
| P1 | 满意度指标修正 | ef155d0 |
| P2 | 关键词词库扩充 | ef155d0 |
| D1 | Dashboard 数据硬编码 | ef155d0 |
| D2 | latency_ms 字段写入 | ef155d0 |
| D3 | 报表3D散点图用 Math.random() | c6778d2 |
| B1 | KnowledgeManage 标签映射错误 | 483a99a |
| — | 数字人预览常驻渲染 + 850px | c6778d2 |
| 热力图#1 | change_pct=100 误导 → None | 待提交 |
| 热力图#2 | 中间件 guest_allowed 冗余条目 | 待提交 |
| 热力图#3 | catch(e) 中 error.message（已修复） | 室友提交 |
| 热力图#6 | 强度值硬编码 0.6 → 常量 | 待提交 |
| 热力图#7 | API 硬编码 localhost:3000 → 动态 | 待提交 |
| 热力图#8 | SMW 指令中心未展示 crowd | 待提交 |
| Q2 | 调试代码清理（18处） + logger 工具 | 待提交 |












● 要补吗？emotion2vec 替换掉 librosa
  规则，语音侧也用模型推理，这样语音+文本双模型融合，就是名副其实的多模态情感分析了。大概 30 分钟能搞完。

✻ Brewed for 1m 59s

>
  ● 要补吗？emotion2vec 替换掉 librosa
    规则，语音侧也用模型推理，这样语音+文本双模型融合，就是名副其实的多模态情感分析了。大概 30 分钟能搞完。
  补啥，没看懂

● 现在的 voice_emotion.py 是人工规则——用几个声学指标（响度、音高、语速）写 if-else 判断情绪，不是 AI 模型。

  emotion2vec 是阿里达摩院开源的语音情感模型，给它一段音频，它直接用神经网络判断"高兴/难过/愤怒/中性"，带置信度分数。

  要补的就是：把 voice_emotion.py 里的规则判断换成 emotion2vec 模型推理，这样：

  ┌────────┬────────────────────────────┬──────────────────┐
  │        │            现在            │      补完后      │
  ├────────┼────────────────────────────┼──────────────────┤
  │ 语音侧 │ 人工规则（响度>xx → 兴奋） │ emotion2vec 模型 │
  ├────────┼────────────────────────────┼──────────────────┤
  │ 文本侧 │ DeepSeek 模型              │ DeepSeek 模型    │
  ├────────┼────────────────────────────┼──────────────────┤
  │ 融合   │ 规则+模型混合              │ 双模型融合       │
  └────────┴────────────────────────────┴──────────────────┘

  评分标准里那 15 分"多模态大模型应用"，现在只能算用了 1 个（文本），补完就是语音+文本两个模型融合，货真价实。

  要补吗？

> 此外还有一个问题，如果数字人在问答的时候做了一个动作，这个时候我切到了另一个会话，这个时候动作就一直僵死了

● 先看动画僵死的问题。让我查一下前端代码中会话切换和 Live2D 动作的相关逻辑。

● Explore(Explore session switching and Live2D animation)
  ⎿  Done (23 tool uses · 44.6k tokens · 2m 25s)
  (ctrl+o to expand)

● 分析得很清楚了。让我看具体代码，确认修复点。

  Read 1 file (ctrl+o to expand)

● 现在我来看一下 newChat() 的清理逻辑做个对比。

  Read 1 file (ctrl+o to expand)

● 问题定位清楚了。根因是：切换会话时 stopSpeaking() 只停了语音和口型同步，但没有停止 Live2D 的 action 动画（如
  thinking/introduction 等 looping motion），导致模型卡在动画中途。

  修复方案：两处改动 —

  1. stopSpeaking() 里加 motion 强制停止
  2. loadSessionHistory() 和 newChat() 里加表情重置

● Update(templates\index.html)
  ⎿  Added 6 lines
      2801                      _activeEmotionParams = {};
      2802                  }
      2803              }
      2804 +            // 停止所有 Live2D 动作（防止 thinking/introduction 等循环动作僵死）
      2805 +            if (currentModel && currentModel.internalModel && currentModel.internalModel.motionManage
           +r) {
      2806 +                try {
      2807 +                    currentModel.internalModel.motionManager.stopAllMotions();
      2808 +                } catch (e) { /* ignore */ }
      2809 +            }
      2810          }
      2811
      2812          function speak(audioUrl) {

● 现在给 loadSessionHistory() 加表情重置。

● Update(templates\index.html)
  ⎿  Added 2 lines
      2606                  currentAbortController.abort();
      2607                  currentAbortController = null;
      2608              }
      2609 +            // 重置数字人表情到中性（防止切换会话时表情僵死）
      2610 +            setModelEmotion("neutral");
      2611
      2612              // 切换到目标会话
      2613              sessionId = sessionIdToLoad;

● 同样加到 newChat()。

● Update(templates\index.html)
  ⎿  Added 2 lines
      2540                  currentAbortController.abort();
      2541                  currentAbortController = null;
      2542              }
      2543 +            // 重置数字人表情到中性
      2544 +            setModelEmotion("neutral");
      2545
      2546              localStorage.removeItem("chatSessionId");
      2547              await initSession();

● 改完了。验证一下三处改动。

  Searched for 1 pattern (ctrl+o to expand)

● 改好了，总结一下这个 bug 和修复：

  根因：playModelMotion("thinking") 播放的是循环动画，切换会话时 stopSpeaking() 只停了音频口型，没停动画。模型就一直卡在
   thinking 动作上。

  修复了三处（都在 index.html）：

  ┌──────────────────────┬─────────────────────────────────────┬──────────────────────────────┐
  │         位置         │                改动                 │             作用             │
  ├──────────────────────┼─────────────────────────────────────┼──────────────────────────────┤
  │ stopSpeaking() 末尾  │ motionManager.stopAllMotions()      │ 强制停止所有 Live2D 循环动作 │
  ├──────────────────────┼─────────────────────────────────────┼──────────────────────────────┤
  │ loadSessionHistory() │ 清理后加 setModelEmotion("neutral") │ 切会话时重置表情             │
  ├──────────────────────┼─────────────────────────────────────┼──────────────────────────────┤
  │ newChat()            │ 清理后加 setModelEmotion("neutral") │ 新对话时重置表情             │
  └──────────────────────┴─────────────────────────────────────┴──────────────────────────────┘

  ---
  回到你之前问的 emotion2vec：现在语音情感是手写规则，换成 emotion2vec 模型后语音侧也是 AI 模型推理，配合 DeepSeek
  文本情感做双模型融合，评分标准里"多模态大模型应用"那块就是满分水准了。要补吗？

✻ Sautéed for 4m 32s

※ recap: 动画僵死已修。下一步等你决定：要不要把语音情感从手写规则换成 emotion2vec 模型？

> 还是卡着的啊，我点击了新会话还是卡着的

✶ Flummoxing… (thinking with high effort)

────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
> 
────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
  ⏵⏵ accept edits on (shift+tab to cycle) · esc to interrupt
 ▐▛███▜▌   Claude Code v2.1.104
▝▜█████▛▘  deepseek-v4-pro with high effort · API Usage Billing
  ▘▘ ▝▝    ~\Desktop\total_repository\scenic_ai_digital_guide\admin_ui

✻ Conversation compacted (ctrl+o for history)

  ⎿  Referenced file templates\index.html
  ⎿  Read requirements.txt (13 lines)
  ⎿  Read ..\backend\apps\chat\views.py (484 lines)
  ⎿  Read app.py (468 lines)
  ⎿  Read voice_emotion.py (118 lines)

● 要补吗？emotion2vec 替换掉 librosa
  规则，语音侧也用模型推理，这样语音+文本双模型融合，就是名副其实的多模态情感分析了。大概 30 分钟能搞完。

✻ Cooked for 1m 59s

>
  ● 要补吗？emotion2vec 替换掉 librosa
    规则，语音侧也用模型推理，这样语音+文本双模型融合，就是名副其实的多模态情感分析了。大概 30 分钟能搞完。
  补啥，没看懂

● 现在的 voice_emotion.py 是人工规则——用几个声学指标（响度、音高、语速）写 if-else 判断情绪，不是 AI 模型。

  emotion2vec 是阿里达摩院开源的语音情感模型，给它一段音频，它直接用神经网络判断"高兴/难过/愤怒/中性"，带置信度分数。

  要补的就是：把 voice_emotion.py 里的规则判断换成 emotion2vec 模型推理，这样：

  ┌────────┬────────────────────────────┬──────────────────┐
  │        │            现在            │      补完后      │
  ├────────┼────────────────────────────┼──────────────────┤
  │ 语音侧 │ 人工规则（响度>xx → 兴奋） │ emotion2vec 模型 │
  ├────────┼────────────────────────────┼──────────────────┤
  │ 文本侧 │ DeepSeek 模型              │ DeepSeek 模型    │
  ├────────┼────────────────────────────┼──────────────────┤
  │ 融合   │ 规则+模型混合              │ 双模型融合       │
  └────────┴────────────────────────────┴──────────────────┘

  评分标准里那 15 分"多模态大模型应用"，现在只能算用了 1 个（文本），补完就是语音+文本两个模型融合，货真价实。

  要补吗？

> 此外还有一个问题，如果数字人在问答的时候做了一个动作，这个时候我切到了另一个会话，这个时候动作就一直僵死了

● 先看动画僵死的问题。让我查一下前端代码中会话切换和 Live2D 动作的相关逻辑。

● Explore(Explore session switching and Live2D animation)
  ⎿  Done (23 tool uses · 44.6k tokens · 2m 25s)
  (ctrl+o to expand)

● 分析得很清楚了。让我看具体代码，确认修复点。

  Read 1 file (ctrl+o to expand)

● 现在我来看一下 newChat() 的清理逻辑做个对比。

  Read 1 file (ctrl+o to expand)

● 问题定位清楚了。根因是：切换会话时 stopSpeaking() 只停了语音和口型同步，但没有停止 Live2D 的 action 动画（如
  thinking/introduction 等 looping motion），导致模型卡在动画中途。

  修复方案：两处改动 —

  1. stopSpeaking() 里加 motion 强制停止
  2. loadSessionHistory() 和 newChat() 里加表情重置

● Update(templates\index.html)
  ⎿  Added 6 lines
      2801                      _activeEmotionParams = {};
      2802                  }
      2803              }
      2804 +            // 停止所有 Live2D 动作（防止 thinking/introduction 等循环动作僵死）
      2805 +            if (currentModel && currentModel.internalModel && currentModel.internalModel.motionManage
           +r) {
      2806 +                try {
      2807 +                    currentModel.internalModel.motionManager.stopAllMotions();
      2808 +                } catch (e) { /* ignore */ }
      2809 +            }
      2810          }
      2811
      2812          function speak(audioUrl) {

● 现在给 loadSessionHistory() 加表情重置。

● Update(templates\index.html)
  ⎿  Added 2 lines
      2606                  currentAbortController.abort();
      2607                  currentAbortController = null;
      2608              }
      2609 +            // 重置数字人表情到中性（防止切换会话时表情僵死）
      2610 +            setModelEmotion("neutral");
      2611
      2612              // 切换到目标会话
      2613              sessionId = sessionIdToLoad;

● 同样加到 newChat()。

● Update(templates\index.html)
  ⎿  Added 2 lines
      2540                  currentAbortController.abort();
      2541                  currentAbortController = null;
      2542              }
      2543 +            // 重置数字人表情到中性
      2544 +            setModelEmotion("neutral");
      2545
      2546              localStorage.removeItem("chatSessionId");
      2547              await initSession();

● 改完了。验证一下三处改动。

  Searched for 1 pattern (ctrl+o to expand)

● 改好了，总结一下这个 bug 和修复：

  根因：playModelMotion("thinking") 播放的是循环动画，切换会话时 stopSpeaking() 只停了音频口型，没停动画。模型就一直卡在
   thinking 动作上。

  修复了三处（都在 index.html）：

  ┌──────────────────────┬─────────────────────────────────────┬──────────────────────────────┐
  │         位置         │                改动                 │             作用             │
  ├──────────────────────┼─────────────────────────────────────┼──────────────────────────────┤
  │ stopSpeaking() 末尾  │ motionManager.stopAllMotions()      │ 强制停止所有 Live2D 循环动作 │
  ├──────────────────────┼─────────────────────────────────────┼──────────────────────────────┤
  │ loadSessionHistory() │ 清理后加 setModelEmotion("neutral") │ 切会话时重置表情             │
  ├──────────────────────┼─────────────────────────────────────┼──────────────────────────────┤
  │ newChat()            │ 清理后加 setModelEmotion("neutral") │ 新对话时重置表情             │
  └──────────────────────┴─────────────────────────────────────┴──────────────────────────────┘

  ---
  回到你之前问的 emotion2vec：现在语音情感是手写规则，换成 emotion2vec 模型后语音侧也是 AI 模型推理，配合 DeepSeek
  文本情感做双模型融合，评分标准里"多模态大模型应用"那块就是满分水准了。要补吗？

✻ Worked for 4m 32s

※ recap: 动画僵死已修。下一步等你决定：要不要把语音情感从手写规则换成 emotion2vec 模型？

> 还是卡着的啊，我点击了新会话还是卡着的，此外现在点击卡片他也没有反应了，即还是僵死在讲解的动作

● 动画彻底卡死了？可能是 stopAllMotions() 方法名不对。让我查一下 pixi-live2d-display 的实际 API。

  Searched for 7 patterns, listed 2 directories (ctrl+o to expand)

● Bash(cd "C:\Users\Lenovo\Desktop\total_repository\scenic_ai_digital_guide\digital_human" && cat package.json
      2>/dev/null || cat package-lock.json 2>/dev/null || echo…)
  ⎿  no package files

● Bash(cd "C:\Users\Lenovo\Desktop\total_repository\scenic_ai_digital_guide\digital_human" && ls node_modules
      2>/dev/null || echo "no node_modules")
  ⎿  no node_modules

● stopAllMotions() 这个方法可能不存在于这个版本的库中。而且用户说点击也没反应，这说明整个模型可能因为我的修改更糟了。让
  我先恢复一下，换一条路走。

  Searched for 3 patterns (ctrl+o to expand)

● 先撤销可能有问题的 stopAllMotions()，换一种更可靠的方式。

● Update(templates\index.html)
  ⎿  Added 2 lines, removed 5 lines
      2806                  }
      2807              }
      2808              // 停止所有 Live2D 动作（防止 thinking/introduction 等循环动作僵死）
      2809 -            if (currentModel && currentModel.internalModel && currentModel.internalModel.motionManage
           -r) {
      2810 -                try {
      2811 -                    currentModel.internalModel.motionManager.stopAllMotions();
      2812 -                } catch (e) { /* ignore */ }
      2813 -            }
      2809 +            // 通过播放 introduction_end 将模型恢复到待机姿态
      2810 +            playModelMotion("introduction_end");
      2811          }
      2812
      2813          function speak(audioUrl) {

● 等一下，问题更清楚了。我把 playModelMotion 放进 stopSpeaking() 里导致了一个新问题——点击数字人时也会调
  stopSpeaking()，结果刚播放的问候动作立刻被 introduction_end 覆盖了，所以点击没反应。

  正确做法是：只在切换/新建会话时重置动作，不在 stopSpeaking() 里做。

● Update(templates\index.html)
  ⎿  Removed 3 lines
      2805                      _activeEmotionParams = {};
      2806                  }
      2807              }
      2808 -            // 停止所有 Live2D 动作（防止 thinking/introduction 等循环动作僵死）
      2809 -            // 通过播放 introduction_end 将模型恢复到待机姿态
      2810 -            playModelMotion("introduction_end");
      2808          }
      2809
      2810          function speak(audioUrl) {

● 现在给 newChat() 和 loadSessionHistory() 加动作重置（在 stopSpeaking() 之后）。

● Update(templates\index.html)
  ⎿  Added 2 lines, removed 1 line
      2540                  currentAbortController.abort();
      2541                  currentAbortController = null;
      2542              }
      2543 -            // 重置数字人表情到中性
      2543 +            // 重置数字人表情和动作到中性（防止上一会话的动作僵死）
      2544              setModelEmotion("neutral");
      2545 +            playModelMotion("introduction_end");
      2546
      2547              localStorage.removeItem("chatSessionId");
      2548              await initSession();

● Update(templates\index.html)
  ⎿  Added 2 lines, removed 1 line
      2609                  currentAbortController.abort();
      2610                  currentAbortController = null;
      2611              }
      2612 -            // 重置数字人表情到中性（防止切换会话时表情僵死）
      2612 +            // 重置数字人表情和动作到中性（防止切会话时动作僵死）
      2613              setModelEmotion("neutral");
      2614 +            playModelMotion("introduction_end");
      2615
      2616              // 切换到目标会话
      2617              sessionId = sessionIdToLoad;

● 让我确认下有哪些模型和 currentModelKey 的设置。

  Searched for 2 patterns, read 1 file (ctrl+o to expand)

● 好的，现在来验证最终的三处改动。

  Read 1 file (ctrl+o to expand)

● 现在的逻辑是：

  - stopSpeaking()：只停语音和口型，不动 Live2D 动作（所以点击角色不受影响）
  - newChat() / loadSessionHistory()：停语音 → 断 SSE → 重置表情 → 播放 introduction_end（回待机姿态）

  这样：
  - 点角色：问候动作正常播放，不会被干扰
  - 切会话/新对话：introduction_end 会覆盖掉卡住的 thinking/introduction 循环动画，把模型拉回待机状态

  你刷新试试看，点角色和切会话应该都正常了。
