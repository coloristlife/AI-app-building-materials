
https://www.youtube.com/watch?v=wFbgrPmVXb0

## 第 1 章：预告与开场（Trailer & intro）
* **开场白与自我介绍**：视频一开始，亚当（Adam）在桌子旁说道：“我需要这个狗头出现在我的桌子上。”随后他出场介绍自己是本片的主演，并预告今天要展示这部电影是如何制作的、如何做出令人印象深刻的打斗场面、如何创造像他这样帅气的角色等内容 [0:18]。
* **插曲与短片背景**：正当亚当说话时，另一个声音打断了他并质疑他为什么还没走。亚当将其赶走（“出去。去猎点什么东西”），并向观众道歉。他透露这部短片只用了两天时间就通过 Higgsfield 制作完成了 [0:35]。
* **教程大纲与提示**：接下来，他将展示如何编排打斗动作、把控演技，以及如何通过精确的提示词、技能和步骤来指导镜头，供观众在自己的下一部电影中借鉴。同时，他也会指出哪些失误花费了积分以帮助大家避坑 [0:40]。
* **项目建立**：每一个提示词和素材（包括跳过的镜头）都在下方的博客文章中。制作的第一步是在 Cinema Studio 中创建一个项目，实行每个场景一个文件夹的规范，并在其中设立角色、地点和道具的子文件夹 [1:01]。

---

## 第 2 章：前期设置与角色设计（Setup & character design）
* **前期准备**：前期的一点小设置，能省去后期大量的滚动查找时间。这里使用了一套关于场景结构、打斗和演技的技能 [1:11]。
* **主角亚当的诞生**：亚当最初是以作者为原型设计的：白发、半吸血鬼、专门猎杀狼人 [1:20]。作者将自己的照片以及苍白皮肤、冰蓝色眼睛、长皮衣等备注发给 Claude，要求提供卷发和直发两个版本 [1:24]。Claude 将其扩展为详细的提示词 [1:31]。

![[Pasted image 20261127122305.png]]

图片中显示的英文提示词内容如下：

### 英文原文
> Use my photo as the starting point for a white-haired, half-vampire character who hunts werewolves. Pale skin, icy blue eyes, an athletic build, light stubble, and a small eyebrow scar. Keep some resemblance to me, but make the face sharper and more rugged.
> He wears an open, floor-length black leather coat, a black T-shirt, wide black leather trousers, pointed black boots, and silver accessories.
> Write two separate GPT Image 2.5 prompts: one with short curly white hair, one with straight white hair pushed back. Keep the outfit and layout consistent. Each image should have a full-body view on the left and a face close-up on the right, on a plain gray background with neutral lighting.

---

### 中文翻译
> 以我的照片为起点，创作一个白发、半吸血鬼、专门猎杀狼人的角色。拥有苍白的皮肤、冰蓝色的眼睛、健美的身材、淡淡的胡渣，以及眉毛上的一个小伤疤。保留一些与我的相似度，但让脸部轮廓更立体、更硬朗。
> 他身穿一件敞开的及地黑色长皮衣、黑色 T 恤、宽版黑色皮裤、黑色尖头靴，并佩戴银色饰品。
> 请编写两个独立的 GPT Image 2.5 提示词：一个拥有短白卷发，另一个拥有向后梳的直白发。保持服装和布局一致。每张图片左侧应为全身照，右侧应为面部特写，背景为纯灰色，光线中性。

详细内容见：[[使用claude 的提示词分解 - 人物图片]]

* **生成与初筛的问题**：由于作者惯用的 Soul 模型不支持图生图，这里改用 GPT Image 2.5 配合原照进行生成 [1:33]。虽然生成的两个版本看起来不错，但仔细观察会发现皮肤上有奇怪的斑点和色块，头发看起来受损，远不如作者本人的头发健康，衬衫质感也不理想 [1:44]。
![[Pasted image 20261127134518.png]]
* **动画化暴露的缺陷**：当尝试让这个初版角色动起来时，会发现皮肤显得超级脏、呈塑料质感（plastic skin），头发死气沉沉：
![[Pasted image 20261127134601.png]]

并且伴随着大量移动的诡异 GPT 伪影，整体显得非常廉价 [1:56]。
![[Pasted image 20261127134639.png]]
---

## 第 3 章：皮肤、头发与织物材质优化（Skin, hair & fabric textures）
* **Seedream 的材质修正**：为了解决上述问题，作者使用了 Seedream [2:07]。
**Seedream** 是**中国**的模型，它是由**字节跳动（ByteDance）**旗下的 Seed 团队（以及火山引擎 ModelArk 等平台）所研发和推出的原生图像创作与编辑大模型系列（例如 Seedream 4.0、Seedream 5.0、Seedream 5.5 等）。该模型在国内常应用于“即梦 AI”及“豆包”等生态中。


* **参考资料输入**：只需放入亚当的模型表，再添加他的头发(HAIR)、皮肤(SKIN)、织物(T-SHIRT FABRIC)以及背景(BACKGROUND) 的参考镜头（这些很容易在网上找到） [2:09]。

![[Pasted image 20261127134904.png]]

* **细节指定**：随后指定从每个图像中提取的内容（例如从一张图提取发丝，从另一张提取皮肤细节），并规定什么需要保持一致 [2:17]。
![[Pasted image 20261127135054.png]]

图中给 seedream 的提示词如下：

<font color="#c0504d">以我的照片为起点，创作一个白发、半吸血鬼、专门猎杀狼人的角色。拥有苍白的皮肤、冰蓝色的眼睛、健美的身材、淡淡的胡渣，以及眉毛上的一个小伤疤。保留一些与我的相似度，但让脸部轮廓更立体、更硬朗。  </font>
<font color="#c0504d">他身穿一件敞开的及地黑色长皮衣、黑色 T 恤、宽版黑色皮裤、黑色尖头靴，并佩戴银色饰品。  </font>
<font color="#c0504d">请编写两个独立的 GPT Image 2.5 提示词：一个拥有短白卷发，另一个拥有向后梳的直白发。保持服装和布局一致。每张图片左侧应为全身照，右侧应为面部特写，背景为纯灰色，光线中性。</font>


* **效果对比**：这就像是给 3D 角色贴图，赋予了表面更逼真的细节 [2:24]。最终生成的干净角色版本，拥有自然的毛孔而非色块，头发的运动也真正像真实的头发一样 [2:33]。

下图左边是之前的版本，右边是改进后的版本：
![[Pasted image 20261127135303.png]]

* **声音与视频参考的预告**：只需一分钟，这个模型表就会被转化为带有定制声音的、完全可复用的视频参考 [2:45]。但在那之前，还需要完成配角的选定 [2:53]。

---

## 第 4 章：挑选配角（Casting supporting characters）
* **反派维克托（Victor）**：借助 AI Cast 模型。设定好预算、时代和原型后微调特征。这在“知道角色类型但不知道具体长相”时是个绝佳的捷径 [2:57]。作者批量生成了一批 40 多岁、高个、灰发、有胡须且穿正装的人选：
![[Pasted image 20261127135741.png]]

并从中挑中了最契合故事氛围的一个 [3:09]。
![[Pasted image 20261127135810.png]]

* **老板罗恩（Ron）**：通过 Claude 描绘了一个体型较胖的黑帮老大形象，并使用最便宜且最具创意的模型 Soul Cinema 批量生成了多种选项:
![[Pasted image 20261127135836.png]]

截图中使用的提示词如下，使用的模型是 higgsfield soul cinema:

<font color="#c0504d">一个黑帮大老板的三拼角色设定图，背景为纯色无缝中性灰背景，光线均匀且中性。左侧面板：全身正面照，从头到鞋，平静站立。中间面板：同一人物和服装的全身背面照。右侧面板：面部特写大头照，直视镜头，表情非常严肃、冷酷且不苟言笑。一个体型偏胖、富态、梳着大背头的男子，穿着解开最上面一颗纽扣的白衬衫，佩戴着昂贵的手表和细链子。</font>

最终选定其中之一 [3:19]:

![[Pasted image 20261127140232.png]]
## 第 5 章：视频参考与声音注入（Video references & voices）
* **图像元素与视频元素的对比**：
  * 对比两个剪辑：一个使用**图像元素**，另一个使用<mark style="background:#affad1">视频元素</mark> [3:34]。
  * 图像元素仅展示角色的长相；而<mark style="background:#affad1">视频元素</mark>还能展现面部肌肉的运动方式以及声音，让演技显得自然得多 [3:49]。
* **避免浪费积分的策略**：为了不把积分浪费在面部崩坏的镜头上，作者在构建场景前为所有三个角色都制作了**视频元素** [3:57]。

视频元素不是一张简单的图片，而是一个几秒钟的人物自白视频，如下面右图，其实是个视频：
https://d2ol7oe51mr4n9.cloudfront.net/user_3D7pF85eDDrXn3u1fyXTHtGiEuM/b9d8067e-f857-4c68-9135-e83c2483e66c.mp4#t=0.001 （可以在这个链接里看到效果）

![[Pasted image 20261127140941.png]]

* **录音与生成步骤**：
  * 录制一些像“Ahhh”这样听起来很傻但包含人类真实语调的简单录音（VOICE RECORDINGS)，这样无需模仿特定声音就能让 AI 语音更具生命力 [4:16]。亚当的声音由作者亲自录制，罗恩和维克托则由朋友录制 [4:27]。
![[Pasted image 20261127141130.png]]

  * 制作方法：选择角色生成结果 $\rightarrow$ 创建元素并选择“视频” $\rightarrow$ 上传音频 $\rightarrow$ 添加关于角色如何移动和说话的简短提示词 $\rightarrow$ 点击生成 [4:32]。
![[Pasted image 20261127141259.png]]

上面图片底部输入框中的英文提示词中文翻译的内容如下（使用的是seedream模型）：

<font color="#c0504d">在右侧面板上，为这个角色制作一张高度详细的半身肖像照片——精细展现皮肤和头发的细节。从 @Image 2 中提取发质纹理，并将其应用到 @Image 1 中的这个角色身上。从 @Image 3 中提取皮肤纹理细节并应用到该角色，但让肤色比 @Image 1 中更苍白/更白。将 @Image 5 作为黑色 T 恤的纹理。将 @Image 4 作为背景纹理。在左侧面板上，添加该角色的全身照片——保持不变。</font>

---

## 第 6 章：场景地点与电影级镜头（Locations & cinematic lenses）
* **暗巷场景**：要求四分之三视角以赋予空间深度，并采用 24 毫米变形宽银幕外观、宽画幅、更柔和的边缘和椭圆形光斑 [4:44]。

![[Pasted image 20261127141720.png]]

 图片输入框中的英文提示词内容如下：
<font color="#c0504d">Write a detailed image-generation prompt for a dark, noir alley at night, wide enough for cars to drive through, with an old phone booth against the wall and a dim light inside. Add wet pavement and a little steam rising from the street. Use a 3/4 view and a 24mm anamorphic look with wide framing and softer edges. Keep the noir mood, but add soft ambient light so the corners and shadows retain detail. Empty location, no people or cars.</font>


 **中文翻译**
<font color="#c0504d">编写一个详细的图像生成提示词：描绘一个夜晚黑暗的黑色电影风格（Noir）小巷，宽得足以让汽车通行，墙边靠着一个旧电话亭，里面有一盏昏暗的灯。增加湿润的路面以及从街道上冒出的一丝蒸汽。采用四分之三视角和 24 毫米变形宽银幕（anamorphic）外观，具有宽画幅和柔和的边缘。保持黑色电影的氛围，但要增加柔和的环境光，以便角落和阴影处保留细节。空旷的地点，没有人和车。</font>

详细内容见：[[使用claude 的提示词分解 - 地点图片]]

 Claude 将其扩展为完整提示词后输入 Soul Cinema 生成。最终选定的版本在角落里更亮，电话亭照明良好 [4:55]。
![[Pasted image 20261127145836.png]]

![[Pasted image 20261127145935.png]]

* **罗恩的办公室**：深色木材、大办公桌和皮椅。采用相同的四分之三视角，但改用 35 毫米变形宽银幕外观来获得更紧凑的构图、更好的深度以及足够的阴影细节，营造出坚实的黑色电影（Noir）氛围 [5:02]。
![[Pasted image 20261127150006.png]]

* **技能与运动表现**：为了避免重复输入镜头细节，作者在 Claude 中使用了变形宽银幕技能。运镜测试表明，背景较柔和的镜头能使亚当更加突出，这种视觉风格从参考资料一直延续到了视频中 [5:22]。随后便可开始生成第一个场景 [5:40]。
下面就是没有使用技能（without skill）和使用了技能（with skill)的差别：
![[Pasted image 20261127150105.png]]

---

## 第 7 章：观看视频成品：电话通话（Watch: Phone Call）
* 对应视频片段，展示了罗恩在电话中暴怒、提及“他们杀了肯尼”并要求“我需要这个狗头在我的桌子上”的完整戏剧桥段 [5:43]。
https://d2ol7oe51mr4n9.cloudfront.net/user_3D7pF85eDDrXn3u1fyXTHtGiEuM/44d2db73-da6f-4b07-8693-71d7957cbc20.mp4#t=0.001


---

## 第 8 章：场景提示词与参考资料（Scene prompts & references）
* **资产管理与提示词技能**：将每个资产命名并保存为 Higgsfield 中的元素，同时给 Claude 相同的文本文档和名称，Claude 会在提示词中带上标签以便模型调用正确元素 [6:09]。
![[Pasted image 20261127151254.png]]

结合 Higgsfield 的提示词技能与场景简介，要求 Claude 构建冲突、镜头、机位移动和对话 [6:19]。

![[Pasted image 20261127151358.png]]

图片输入框中的英文内容及对应的中文翻译如下：

### 英文原文
> Refs: @char_ron_video_v1 (Ron, look and voice), @loc_room_ron_v1 (office), @char_adam_video_v1 (Adam), @loc_alley_v1 (alley), @prop_bike (motorcycle).

### 中文翻译
> 参考：@char_ron_video_v1（罗恩，外貌与声音）、@loc_room_ron_v1（办公室）、@char_adam_video_v1（亚当）、@loc_alley_v1（小巷）、@prop_bike（摩托车）。

![[Pasted image 20261127151420.png]]

图片输入框中的英文提示词内容如下：

### 英文原文
> Write a Seedance 2.5 prompt for Scene 1: a 30s phone call between Ron in his office and Adam in an alley. Use the Cinedance format with shots, timings, camera, and an ACTING TASK per character from higgsfield-acting-skill. Refs: @char_ron_video_v1 (Ron, look and voice), @loc_room_ron_v1 (office), @char_adam_video_v1 (Adam), @loc_alley_v1 (alley), @prop_bike (motorcycle). The call is already going, no ringing. Open on a three-quarter extreme close-up of Ron's mouth on the receiver, with a tilted horizon. Use higgsfield-prompt-skill.

### 中文翻译
> 编写一个用于场景 1 的 Seedance 2.5 提示词：罗恩在其办公室与身处小巷的亚当之间进行的一场持续 30 秒的电话通话。使用 Cinedance 格式，包含镜头、时间、摄像机，并使用 higgsfield-acting-skill 为每个角色设定一项表演任务（ACTING TASK）。参考资产：@char_ron_video_v1（罗恩，外貌与声音）、@loc_room_ron_v1（办公室）、@char_adam_video_v1（亚当）、@loc_alley_v1（小巷）、@prop_bike（摩托车）。电话已经在通话中，没有拨号铃声。开场为一个四分之三角度的罗恩嘴部对着听筒的特写镜头，带有倾斜的地平线。请使用 higgsfield-prompt-skill。


* **细节描述的重要性**：光有上面的内容还不够，技能仍需人工导演，作者详细描述了罗恩愤怒升级的过程、喊叫的台词以及机位动向。描述越清晰，Claude 的提示词就越具体 [6:31]。
![[Pasted image 20261127152011.png]]

图片输入框中的英文内容及对应的中文翻译如下：

### 英文原文
> /higgsfield-prompt-skill Write a Seedance 2.5 prompt for Scene 1: a 30s phone call between Ron in his office and Adam in an alley. Use the Cinedance format with shots, timings, camera, and an ACTING TASK per character from higgsfield-acting-skill.
> Refs: @char_ron_video_v1 (Ron, look and voice), @loc_room_ron_v1 (office), @char_adam_video_v1 (Adam), @loc_alley_v1 (alley), @prop_bike (motorcycle).
> The call is already going, no ringing. Open on a three-quarter extreme close-up of Ron's mouth on the receiver, with a tilted horizon.
> Ron's lines, exact and in order:
> "This goddamn puppy need to learn its own place."
> "I knew the things would go south..."
> "NOW THEY KILLED KENNY!"
> "I NEED THIS DOG'S HEAD ON MY TABLE!!!"
> "This piece of sh—"
> Ron goes from nervous to furious. He screams the KENNY line in a three-quarter medium-wide at the desk: he leans in and slams the table, cigarette in his left hand, receiver in his right. On the demand line he jams the mouthpiece to his mouth, with a little spit only while he shouts.
> Adam is a smoking silhouette in a phone booth in a dark alley, cigarette in his left hand, shot from behind, face never shown. His first shot is tight and low from behind, with a tilted horizon and a slow push-in.
> The phone is a matte-black wall box with a steel hook and a heavy black receiver. Adam slams the receiver down in a three-quarter close-up, cutting Ron off mid-word. Frame only the hand, the receiver, and the hook against a dark blur.
> Then he leaves: a close shot from behind as he mounts the bike, a low close-up of the throttle twist with exhaust smoke, then a wide rear three-quarter as he rides into the dark.
> Three-quarter angles throughout, with consistent screen direction. Include lenses, lighting, sound, and each character's emotional build.

### 中文翻译
> /higgsfield-prompt-skill 编写一个用于场景 1 的 Seedance 2.5 提示词：罗恩在办公室与亚当在小巷中进行一场持续 30 秒的电话通话。使用 Cinedance 格式，包含镜头、时间、机位，以及使用 higgsfield-acting-skill 为每个角色设定的表演任务（ACTING TASK）。
> 参考：@char_ron_video_v1（罗恩，外貌与声音）、@loc_room_ron_v1（办公室）、@char_adam_video_v1（亚当）、@loc_alley_v1（小巷）、@prop_bike（摩托车）。
> 电话已经在通话中，没有拨号铃声。开场为罗恩对着听筒的四分之三极特写（嘴部特写），地平线倾斜。
> 罗恩的台词，必须精确且按顺序：
> “这个该死的狗崽子需要知道它自己的位置。”
> “我就知道事情会变糟……”
> “现在他们杀了肯尼！”
> “我需要这个狗头出现在我的桌子上！！！”
> “这个狗屎——”
> 罗恩的情绪从紧张变为愤怒。他在办公桌前以四分之三中远景大喊“肯尼”那句台词：他身体前倾并猛拍桌子，左手拿烟，右手拿听筒。在提出要求的台词时，他将话筒死死贴住嘴巴，只有在呐喊时才喷出一点唾沫。
> 亚当是黑暗小巷中电话亭里的一个抽烟剪影，左手拿烟，从背后拍摄，从未露面。他的第一个镜头是从背后的紧凑低角度切入，伴有倾斜的地平线和缓慢的推入（push-in）。
> 电话是一个哑光黑的墙面挂盒，配有钢制挂钩和沉重的黑色听筒。亚当在四分之三特写中猛地扣下电话听筒，在半句话时打断了罗恩。画面中只框出暗色虚化背景前的的手、听筒和挂钩。
> 随后他离开：骑上摩托车时的背面近景镜头，扭动油门伴随排气烟雾的低角度近景，以及他驶入黑暗中的宽幅后方四分之三镜头。
> 全程采用四分之三角度，保持一致的银幕方向（screen direction）。包含镜头、灯光、声音以及每个角色的情感构建。

详细内容见： [[使用claude 的提示词分解 - 视频]]

* **Seedance 2.5 生成**：整理好元素、构图对象、机位角度运动、动作节奏、灯光、声音和演技等参数后，带上参考资料进入 Seedance 2.5，以 30 秒、21:9 的规格运行多批次生成 [6:53]。

---

## 第 9 章：草稿与镜头筛选（Drafts & take selection）
* **省积分秘籍**：先以 480p 运行草稿，仅用来检查构图和人物站位；选出优胜者后，再把挑中的镜头以 1080p 重新生成 [7:04]。
* **批次结果分析**：
  * 第一批次得到了亚当的开场镜头：机位在他身后升起，四分之三角度展现黑色电影世界 [7:16]。其他批次则出现了亚当位置错误（如卡在电话亭后或正面平扁构图）的问题 [7:23]。
  * 第二条（Take two）给出了罗恩的爆发表演 [7:27]。
  * 第三条在半句话时切断了挂断动作 [7:31]。
  * 最后一批（亚当骑摩托车离开）虽然没有手动指定荷兰角，但随机生成了一个低角度 倾斜视角的紧张感镜头。这证明了分批生成的重要性：相同提示词结果各异，随机抽卡往往能带来意外之喜 [7:34]。
  ![[Pasted image 20261127155432.png]]

* **后期导入**：将选定的批次（take）以 1080p 重建并带入剪辑 [7:51]。随后跳过 B-roll 拆解（提示词在下方博客中），直接进入夜总会场景 [7:59]。
![[Pasted image 20261127155534.png]]

---

## 第 10 章：观看：夜总会场景（Watch: Nightclub Scene）
* 对应视频片段，展示了夜总会环境中亚当入场以及警卫下达“杀了他在内的命令”等视听内容 [8:22]。

---

## 第 11 章：人群与背景动作（Crowds & background action）
* **夜总会地点创建**：在 Soul Cinema 中利用特定提示词生成夜总会地点 [8:48]。场景分为三部分：入口、派对和打斗 [8:50]。
* **区块一：亚当入场**：
  * 最初构思是头顶上方开始、慢动作跟随穿过人群 [8:57]。第一条没有俯拍且人群运动不对劲 [9:03]。
  * 修正方案：要求侧面高角度，以及人群自然移动、跳跃、落地并为亚当让路 [9:07]。
* **群演塑造与对比**：夜总会里亚当是来狩猎的，其他人是来派对的。为了强化对比，挑选了面向镜头跳舞的女性以及享受饮品的两个男性作为镜头 [9:21]。每一个群演都需要有明确的动作（job），不同的行动让背景人群充满生机 [9:32]。
* **警卫反应调整**：警卫发现亚当并由一人下令、另一人开启电击警棍的初版中，警卫动作过于同步且电击效果显得很假 [9:43]。作者为每个人单独赋予了反应并减弱了电流效果，重生成后的版本表现极佳 [9:47]。随后进入打斗部分 [10:05]。

---

## 第 12 章：AI 打斗编排（AI fight choreography）
* **无技能状态的痛点**：最初不使用打斗技能生成的版本中，拳击动作显得很软，亚当看起来很僵硬，缺乏冲击力 [10:12]。
* **打斗技能的应用**：引入打斗技能，其中包含了真实的动作编排原理（打击如何落实、对手如何反应） [10:18]。作者将打斗写成一份列表：人物位置、亚当的动作、每个警卫如何倒下 [10:27]。
* **视听呈现**：中景展示招式，特写让接触感显得真实。该技能极好地维持了打斗物理特性。慢动作下的动态打击、响应式运镜以及夜总会灯光完美撑起了每一个拳头 [10:36]。随后进入第三场景：更多警卫与更密集的打斗 [10:47]。

---

## 第 13 章：观看：走廊打斗（Watch: Corridor Fight）
* 对应视频片段，展示了亚当在狭窄走廊中与极道敌人群体展开激烈近身交锋的动作片段 [11:10]。

---

## 第 14 章：合并镜头与隐藏剪辑（Combining takes & hiding cuts）
* **极道群演生成**：走廊地点与极道成员一同生成，只需一个参考资产，无需为每个角色单独创建 [11:10]。
* **运镜与打斗技能**：希望摄像机身处动作内部，在亚当和警卫之间剧烈晃动、鞭甩 [11:19]。没有打斗技能时姿态尴尬、打击无力。使用打斗技能并详细规定脚部落点与倒地方向后，效果脱胎换骨 [11:24]。
* **四条镜头无缝拼接**：
  1. 警卫对话（带演技技能） [11:38]。
  2. 亚当入场与打斗开始，利用快速的侧向鞭甩摇摄（whip pan）在运动中巧妙隐藏剪辑点，维持动作流畅 [11:41]。
  3. 延续打斗并解决最后两个警卫 [11:48]。
  4. 给出结局镜头 [11:53]。
  * 整个打斗由四条镜头组成，由于剪辑点全部踩在运动中，因此完全看不出缝隙 [11:55]。接下来进入维克托的办公室 [12:00]。

---

## 第 15 章：观看：办公室预览（Watch: Office Preview）
* 对应视频片段，展示了亚当进入维克托办公室，双方坐下、维克托要求“坐下，喝一杯”的对峙开端 [12:10]。

---

## 第 16 章：重新打光与匹配角度（Relighting & matching angles）
* **重新打光而非重抽卡**：办公室第一批生成结果显得冷而蓝。
![[Pasted image 20261127160103.png]]

虽然房间不错但情绪不对，作者没有重新抽卡（re-roll），而是直接使用了claude进行了重新打光（relit it）。 
![[Pasted image 20261127155941.png]]

**图中提示词的中文翻译：**
以这张照片作为地点参考，写一个提示词，**仅**将光照更改为室内重点装饰光源（accent light sources）。

效果大幅改善 [12:19]：

![[Pasted image 20261127160130.png]]

* **构建对话的第二视角**：作为对话场景需要正反打切换。因此需要生成房间的另一面——面向门、带有后方走廊的视角 [12:29]。同时要求在门把手附近带有破损，以便亚当待会踹门 [12:33]。空间逻辑上，沙发在维克托身后，门在亚当身后，模型对方向有明确认知 [12:37]。

![[Pasted image 20261127160216.png]]

**图中提示词的中文翻译：**
创建该地点的反向视角（正反打/背面视角），展现入户门。门把手周围应有轻微的损坏，因为角色是通过踢门闯入的。门外应该延伸出一条具有纵深感的走廊。房间的内部装潢、设计和风格必须与已批准的主场景地点完全一致。

![[Pasted image 20261127160338.png]]




* **对话剪辑规则**：<mark style="background:#affad1">台词逐字输入或由模型重写剧本；不要规划每一个镜头，而是给予镜头规则让技能自主构建镜头列表</mark> [12:42]。

![[Pasted image 20261127160523.png]]

**图中提示词的中文翻译：**

编写一个关于亚当和维克托之间 30 秒对话场景的提示词。

元素：  
@char_victor_video_v1、@char_adam_video_v1、@prop_adam_pistol、@loc_room_victor_sofa_v1、@loc_room_victor_door_v1（在此参考资料中门已经被踢开了，但在亚当闯入之前它应该是关着的）

场景：深夜的维克托办公室。维克托坐在沙发上抽雪茄。亚当一脚把门踢开并走向他——他是来为肯尼的死杀死维克托的。亚当没有大喊大叫，他很平静，就像一个宣读判决的行刑者。维克托也没有崩溃，他只是对枪笑了笑。这是一场定力的决斗，谁先失去冷静谁就输。

对话（逐字逐句）：  
维克托：“哦，亚当。我一直在等你。坐下。喝一杯。”  
亚当：“肯尼走了。” ——在说“走了”时，他用手背将桌子上的杯子挥落  
亚当：“有一条界线，维克托。比你老。比我老。比这个——这座腐烂的城市还要老。你越过了它。是时候……是时候付出代价了！” ——在最后几个字时举起枪  
维克托大笑，放下雪茄，站起身：“还在为那些可怜的小人物跑腿吗？”  
维克托：“你和我们是一伙的，孩子。一直都是。”

镜头：手持摄影，广角镜头采用荷兰角（倾斜视角），其余为不同角度的特写，没有任何正对平拍。保持轴线。  
以广角收尾：亚当在画幅左侧瞄准，维克托在画幅右侧微笑着。  
这是 A 部分，B 部分从这里继续。


* **处理穿帮瑕疵**：对白进行到“肯尼走了”时，画面中的玻璃杯意外破碎打乱了镜头[13:03]。 
![[Pasted image 20261127160738.png]]

![[Pasted image 20261127160751.png]]

作者希望这是一场决斗。谁先失去冷静谁就输，但现在，两个人都保持冷静。  维克托需要情绪崩溃。而且注意这个玻璃杯。  这破坏了镜头。所以作者回到 Claude，要求它使用演技技能修改提示词。


---

## 第 17 章：对话与演技（Dialogue & acting）
* **演技技能实测**：该技能被称为 Higgsfield Acting Skill，它能围绕角色试图从对方身上得到什么来组织表演 [13:17]。测试对比显示出演员表现力的巨大差异 [13:28]。


* **应用到维克托场景**：开启演技技能，输入两人的身份、诉求以及三项修正（亚当台词缩短、无玻璃杯、留出停顿空间） [13:36]。生成的对白如“有一条界线，维克托……”显得十分自然，真正有了真实对话的质感 [13:48]。

* **后续精修（Pass 2）**：将另外三项修正发送给 Claude：1. 去掉踹门带来的灰尘和碎木屑；2. 围绕亚当移动以便在台词期间锁定他的面部；3. 锁定房间结构（亚当身后的门与维克托身后的沙发） [14:02]。最终的对话成片由六个不同批次的优质时刻拼接而成 [14:13]。
![[Pasted image 20261127161140.png]]


上面图片中claude的输入框中的英文内容及对应的中文翻译如下：

### 英文原文
> Let's revise the prompt. Run it through `/higgsfield-acting-skill`, give both characters more depth, and follow the changes below.
> 
> What changes:
> 1. Adam no longer knocks the glass off the table.
> 2. Adam's line is shorter — the repetition sounds awkward on screen.
> 3. Victor no longer stays calm to the end: his amusement turns into anger.
> 
> Characters:
> ADAM — a calm, brutal executioner. He came to collect a debt for Kenny, not to argue. The hatred lives in his eyes and his low voice, but he never shouts.
> VICTOR — a cunning boss, leader of the rival gang. He wants Adam on his side, and it infuriates him that Adam works for the "sad little people" who stand against him.
> 
> Scene, beat by beat:
> Adam kicks the office door open. Dust and splinters fly. Victor sits on the sofa smoking a cigar and greets him with a sly smirk:
> Victor: "Oh, Adam. I've been waiting for you. Sit down. Have a drink."
> Adam looks at the glass on the table — doesn't touch it — then raises his eyes to Victor. A pause. Coldly:
> Adam: "Kenny's gone."
> Another pause. Then, low and level, anger held under the voice:
> Adam: "There's a line, Victor. You knew exactly where it was. You stepped over it anyway. Now it's time to pay."
> He raises the gun at Victor on "Now it's time to pay."
> Victor laughs at the threat. The laugh dies, and the amusement turns into anger. He puts out the cigar and stands up.
> Victor (raising his voice): "Still running errands for those sad little people?"
> Victor (pointing at Adam): "You're one of us, kid. Always were."
> 
> Camera and timing:
> Give the dialogue enough time — the actors shouldn't rush, the pauses matter.
> Mix wide, medium and close shots, with interesting angles and dutch tilts.
> Keep a slight, smooth camera movement throughout, with one panning shot.


### 中文翻译

> 让我们修改提示词。通过 `/higgsfield-acting-skill` 运行它，赋予两个角色更多深度，并遵循以下更改。
> 
> 更改内容：
> 1. 亚当不再把桌子上的玻璃杯打翻。
> 2. 亚当的台词变短了——重复的台词在银幕上听起来很尴尬。
> 3. 维克托不再保持冷静直到最后：他的好笑/玩味变成了愤怒。
> 
> 角色：
> 亚当 — 一个冷静、残酷的行刑者。他是来为肯尼讨债的，而不是来争辩的。仇恨存在于他的眼中和低沉的嗓音中，但他从不大喊大叫。
> 维克托 — 一个狡猾的老板，敌对帮派的头目。他想让亚当站在他这边，而亚当却为那些与他作对的“可怜小人物”效力，这让他大发雷霆。
> 
> 场景，按节拍推进：
> 亚当一脚踢开办公室的门。灰尘和木屑飞扬。维克托坐在沙发上抽雪茄，带着狡猾的坏笑迎接他：
> 维克托：“哦，亚当。我一直在等你。坐下。喝一杯。”
> 亚当看着桌子上的玻璃杯——没有碰它——然后将目光投向维克托。停顿。冷冷地：
> 亚当：“肯尼走了。”
> 又一次停顿。然后，声音低沉平稳，怒火压抑在声音之下：
> 亚当：“有一条界线，维克托。你清楚地知道它在哪里。你还是跨过去了。现在是付出代价的时候了。”
> 他在说“现在是付出代价的时候了”时，将枪指向维克托。
> 维克托对这个威胁发出笑声。笑声渐渐消失，好笑变成了愤怒。他掐灭雪茄并站起身。
> 维克托（提高音量）：“还在为那些可怜的小人物跑腿吗？”
> 维克托（指着亚当）：“你和我们是一伙的，孩子。一直都是。”
> 
> 摄像机与节奏：
> 给对话充足的时间——演员不应匆忙，停顿很重要。
> 混合使用广角、中景和特写镜头，采用有趣的视角和荷兰角倾斜。
> 全程保持微小、平滑的镜头运动，包含一个摇镜头（panning shot）。

可以根据视频的效果进一步的修改给claude的提示词，使之生成新的视频AI的提示词：

![[Pasted image 20261127161917.png]]

**图中提示词的中文翻译：**

去掉亚当一脚踢开门时飞溅出的灰尘和木屑。

对于镜头 4，我希望摄像机绕着角色移动。之前从枪支上移到他脸上的摄像机摇镜头耗时太长，导致我们在摄像机上升的过程中错过了对话中的情感。

另外，锁定房间布局：在亚当与维克托相对而立的广角镜头中，背景应该是侧墙，而不是沙发或门。门口在亚当身后；沙发在维克托身后。

![[Pasted image 20261127162214.png]]

**视频效果**： https://d2ol7oe51mr4n9.cloudfront.net/user_3D7pF85eDDrXn3u1fyXTHtGiEuM/d6cd1d2f-7b87-49f5-88d2-e098e1481a17.mp4#t=0.001

---

## 第 18 章：带参考资料的视觉特效（Visual effects with references）
* **剧情延续与变身尝试**：要求 Claude 延续场景 30 秒：亚当向维克托开枪，但未能阻止对方 [14:22]。尝试在摄像机运镜上做出变化 [14:28]。编辑技巧上，重复维克托上一代中的最后一句台词作为重叠，方便控制剪辑点 [14:31]。


* **子弹特效穿帮与修正**：初版中开枪的子弹看起来像个金属球且形态不断改变（甚至飞回脑子里） [14:45]。

* **特定参考的引入**：作者添加了两个特定参考：一个是想要的用过子弹的外形，另一个是维克托额头带有正确尺寸伤口的照片 [14:52]。同时在提示词中明确事件顺序：子弹出来、落地、伤口保持可见直到被镜头遮挡 [15:00]。调整后得到了完美的子弹特写，可跟随子弹从前额落到地板 [15:07]。变身环节则利用亚当的背影巧妙遮挡了形态转变 [15:12]。

---

## 第 19 章：角色位置与打斗场面调度（Character positions & fight blocking）
* **舞台限缩**：房间两侧适合对话，但对决战打斗而言容易导致模型混乱，因此将舞台缩小到红色沙发两米范围内 [15:20]。
* **场面调度参考（Blocking reference）**：
  * 技巧：将一张地点图片转为 Seedance 中的短房间导览（room tour），从而获得同一空间的不同侧面视图 [15:33]。
  * 抓取俯视画面，标明亚当和维克托的起点（维克托在沙发旁，亚当在对面），并将该图在 Claude 和 Seedance 中作为场面调度参考输入，规定其为起始位置 [15:37]。
* 生成的镜头取得了满意的特写冲击力，随后需要补充正常速度下的更宽角度以方便观众看清动作 [15:58]。

---

## 第 20 章：单视频衍生新角度（New angles from one video）
* **核心诀窍**：利用现有的一段打斗视频，输入给 Claude 并要求根据相同的动作编排从不同的摄像机位置（更宽视角、低角度、穿过家具的视角）生成新画面 [16:02]。
* 将生成的不同机位视频参考连同详细提示词输入 Higgsfield，就能在保持动作一致的前提下获得低角度和穿透家具的丰富视图，最后挑选契合原镜头的时刻剪辑进去 [16:11]。

---

## 第 21 章：延伸镜头（Extending shots）
* **Extend 功能的使用**：当某个喜欢的镜头在动作完成前提前结束时，可在 Cinema Studio 中使用“扩展（Extend）”功能来多争取几秒钟 [16:32]。
* **操作流程**：查看原镜头的提示词与参考 $\rightarrow$ 选择向前扩展（Forward extend） $\rightarrow$ 粘贴后续动作提示词（如亚当完成动作后摄像机推向他的脸） $\rightarrow$ 获得流畅的整体运镜流向 [16:42]。片中的最后一个场景仅用了一个提示词便完成（详情见下方博客） [17:04]。

---

## 第 22 章：观看：完整短片（Watch: Full Short Film）
* 对应视频后半段的完整短片播放，串联了电话咆哮、夜总会潜入与打斗、走廊巷战、办公室对峙、枪击变身及最终对决的所有最终成片画面 [17:13]。

---

## 第 23 章：片尾与社群反馈（Outro & community feedback）
* 作者呼吁观众尝试这套工作流与技巧，并将成片分享到 Discord 社群中，未来有机会在节目中进行拆解 [21:07]。视频最后在轻松的互动中收尾 [21:13]。