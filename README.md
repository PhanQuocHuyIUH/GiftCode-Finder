# 🎁 GiftCode Finder

Tự động lấy giftcode game từ các trang web, cập nhật nhiều lần mỗi ngày (dày nhất quanh nửa đêm giờ Việt Nam) bằng GitHub Actions.
Mở link là có code, bấm vào code là sao chép. Thêm mục **Cập nhật TFT**: mọi thay đổi tăng/giảm
sức mạnh của từng bản cập nhật Đấu Trường Chân Lý, theo từng mùa.

**👉 Xem code: https://phanquochuyiuh.github.io/GiftCode-Finder/**

Mọi icon (tướng, trang bị, monster…) được tải về và đăng kèm trang (thư mục `icons/`, thu nhỏ
dạng WebP, giữ trong bộ nhớ đệm giữa các lần chạy), nên vẫn hiện khi máy người xem không vào được máy chủ
ảnh gốc. Giao diện tông xanh dương, có nút ☀/☾ để chuyển sáng/tối (mặc định theo máy, lựa chọn được nhớ trên
máy đó). Trang web được chia vùng rõ ràng: phần đầu trang (số code đang dùng được), **Sắp hết hạn** (chỉ
hiện khi có), **Chọn game**, và **Code mới nhất** để bấm chép ngay. Giao diện dùng nền trung tính và
một màu nhấn; màu khác chỉ xuất hiện khi mang nghĩa (xanh = tăng sức mạnh, đỏ = giảm, vàng = sắp hết
hạn). Mỗi game có link riêng để lưu ra màn hình chính điện thoại:
[Wuthering Waves](https://phanquochuyiuh.github.io/GiftCode-Finder/#/wuthering-waves) (dạng `…/#/<id game>`).

### ⚔️ Cập nhật TFT (Đấu Trường Chân Lý)

[`…/#/tft`](https://phanquochuyiuh.github.io/GiftCode-Finder/#/tft) (hoặc `…/#/tft/18.5` cho một bản):

- **Chọn mùa** (Mùa 18 — Đại Ngàn Kỳ Bí, Mùa 17 — Thần Không Gian…) rồi chọn bản cập nhật của mùa
  trên một dải ngang (bản mới nhất ở đầu).
- Mỗi bản có số **▲ tăng / ▼ giảm / ◆ điều chỉnh**, thanh cân bằng, ảnh tiêu điểm của Riot và danh
  sách **được tăng / bị giảm sức mạnh** nhiều nhất.
- Lọc theo **tướng, tộc/hệ, trang bị, nâng cấp (lõi), cơ chế, chế độ chơi**; mỗi tướng/trang bị là
  một thẻ có biểu tượng, chỉ số cũ → mới.
- Gõ tên (vd. `Ahri`, không cần dấu) và bật **Tìm trong cả mùa** để xem lịch sử tăng/giảm của nó qua mọi bản
  trong mùa.
- **Tra cứu thông số** ([`…/#/tft/tra-cuu`](https://phanquochuyiuh.github.io/GiftCode-Finder/#/tft/tra-cuu)):
  toàn bộ tướng theo giá tiền, tộc/hệ, trang bị và nâng cấp của mỗi mùa. Bấm vào một tướng (hoặc vào
  tên tướng/trang bị trong bản cập nhật) để mở bảng thông số: máu, SMCK, tốc đánh, giáp, kháng phép,
  năng lượng, tầm đánh, chí mạng, kỹ năng với chỉ số 1★/2★/3★, các mốc tộc/hệ, công thức trang bị,
  số liệu mới nhất theo patch notes và lịch sử tăng/giảm trong mùa.
  - **Nâng cấp (lõi):** lọc theo **giai đoạn xuất hiện 2-1 / 3-2 / 4-2** và theo bậc. Dữ liệu này lấy
    từ các thẻ ẩn trong dữ liệu game (vd. Triệu Gọi Hỗn Mang chỉ ở 4-2). Mặc định chỉ hiện lõi đang có
    trong vòng chọn của bản hiện tại; lõi chỉ đến từ nguồn khác hoặc đã gỡ được ẩn sau một nút.
  - **Trang bị:** chia theo trang bị ghép, thành phần, Ánh Sáng, Tạo tác (Ornn), Ấn, hỗ trợ, cơ chế
    mùa, tiêu hao; có chỉ số, hiệu ứng và công thức ghép nhỏ.
  - **Phần thưởng & lõi đặc biệt:** bảng phần thưởng **có tỉ lệ** của lõi và tộc/hệ (8-Bit, Hyperpop, True Damage,
    Collab, Twisted Fate, Ionic Spark, Mã Gian Lận, Gói/Hộp Tăng Cường, Triệu Gọi Hỗn Mang, Kỳ Vọng Bất Ngờ, Ngọc
    PvE…) hiện bằng hình: ô tỉ lệ, vàng, tướng, trang bị kèm số lượng. Từ mùa 19 các bảng này đọc thẳng từ bảng rơi đồ
    của dữ liệu game do [MetaTFT](https://www.metatft.com/tables) công bố (mỗi ngày một lần); các mùa trước giữ bảng
    đã lấy từ LoLCHESS.GG (trang này nay chặn truy cập tự động nên không đọc nữa). Dùng chung bộ lọc
    giai đoạn 2-1/3-2/4-2 và bậc Bạc/Vàng/Kim cương.

Từ mùa 19 TFT chạy trên client riêng (Unreal) nên Community Dragon không còn dữ liệu: chỉ số, kỹ năng
(có số theo 1★/2★/3★), tộc/hệ, trang bị và nâng cấp (kèm bậc và vòng xuất hiện 2-1/3-2/4-2) lấy từ dữ liệu
game do [MetaTFT](https://www.metatft.com/tables) công bố, bằng tiếng Việt của Riot; biểu tượng từ
[Data Dragon](https://developer.riotgames.com/docs/tft) của Riot. Khi MetaTFT không đọc được, trang lùi về
Data Dragon và [League of Legends Wiki](https://wiki.leagueoflegends.com/en-us/TFT:List_of_champions/Base_statistics/Set_19)
(tiếng Anh) như trước. Bản vá giữa phiên bản (19.1b, c, d…) có ở bài tiếng Anh trước bài tiếng Việt nên được ghép
vào từ bài tiếng Anh.

Dữ liệu đọc từ [bài patch notes chính thức tiếng Việt](https://teamfighttactics.leagueoflegends.com/vi-vn/news/tags/patch-notes/)
của Riot (bản nào chưa có tiếng Việt thì lấy tiếng Anh), tên và biểu tượng tướng/trang bị từ
[Community Dragon](https://www.communitydragon.org/) (bảng thông số lưu ở [`data/tft_db/`](data/tft_db),
dựng lại mỗi ngày và khi có bản mới). Tăng hay giảm được xếp tự động theo con số
(năng lượng, hồi chiêu, giá tiền giảm là *tăng* sức mạnh), nên vài dòng có thể chưa chuẩn. Cấu hình ở
[`config/tft.yaml`](config/tft.yaml); lịch sử lưu trong [`data/tft.json`](data/tft.json) nên các mùa
cũ vẫn còn khi Riot không liệt kê nữa.

### 🐉 Neo Monsters (ZigZaGame)

[`…/#/neo`](https://phanquochuyiuh.github.io/GiftCode-Finder/#/neo):

- **Tra cứu monster:** mỗi dòng tiến hoá là một thẻ (dạng cuối, dạng được tier list xếp hạng), chỉ số hiện thành
  thanh HP/ATK/DEF/SPD như trong game; tìm theo tên hoặc tên kỹ năng (tìm tên dạng 1, dạng 2… vẫn ra đúng dạng đó),
  lọc theo hệ (Fire, Water, Earth, Storm, Shadow, Holy), loài (Dragon, Beast…), vai trò (Combo, Disruption…) và độ
  hiếm, xếp theo HP/ATK/DEF/SPD hoặc tier; nút "Hiện mọi dạng, Shiny, Skin" để xem từng dạng riêng. Bấm vào một
  monster để mở **trang chi tiết** ([`…/#/neo/m/Stormloch`](https://phanquochuyiuh.github.io/GiftCode-Finder/#/neo/m/Stormloch)):
  chọn qua lại các dạng tiến hoá và bản Shiny/Skin/Revived, mỗi dạng có thanh chỉ số (kèm mức cấp 1), Skills,
  Passive Skills, Secret Skill, cách lấy. Thuật ngữ game giữ nguyên tiếng Anh như trong game.
- **Monster vừa ra mắt:** lấy từ nguồn như mọi monster khác. Đo lần Noelith ra mắt (18/12/2026, kết quả trong
  [`data/neo_seen.json`](data/neo_seen.json)): WarRoom có monster mới sau 7–15 giờ, nên monster không nhập tay nữa.
  Banner thì khác: 2 Special Egg mở 23/12 mà sau 37 giờ WarRoom vẫn chưa có, nên banner thiếu được chép thẳng từ
  game (xem Special Egg ở dưới). Công cụ nhập tạm monster (`data/neo_manual.json`,
  `python -m giftcode_finder.neo_manual`, skill `/neo-new-monster`) vẫn còn nhưng không dùng.
- **Nên mua gì** ([`…/#/neo/nen-mua`](https://phanquochuyiuh.github.io/GiftCode-Finder/#/neo/nen-mua)): chấm
  theo tier list cho PvE hoặc PvP: **Nên mua** (Mythic hạng S- trở lên), **Cân nhắc** (Mythic A–B hoặc Legendary
  S trở lên), **Bỏ qua**.
  - **Tự chấm gói:** thấy gói nào trong shop thì gõ các monster trong gói (có gợi ý tên) và giá gem, trang chấm
    ngay và đếm số monster dùng tốt, số gem cho mỗi con dùng tốt; gói lưu trên máy người xem.
  - **Gói mua thẳng bằng gem:** chỉ hiện trong game (không trang nào đăng); nhập ở mục `packs` của
    [`config/neo.yaml`](config/neo.yaml) (đã có 4 Team Bundle và 4 Assorted Egg đang bán). Gói đáng cân nhắc mà có
    từ 3 monster dùng tốt thì thành Nên mua, vì mua là nhận đủ cả gói.
  - **Special Egg, Festival Egg (roll):** tự lấy từ WarRoom, kèm giờ kết thúc. Banner WarRoom chưa có hoặc không
    liệt kê (Festival Egg) thì chép từ màn hình INFO trong game (giả lập trên máy người dùng, qua ADB) vào mục
    `eggs` của [`config/neo.yaml`](config/neo.yaml); khi WarRoom có banner cùng Mythic thì mục đó tự bị bỏ qua.
    Trang ghi tỉ lệ ra (bảng LIST trong game) và luật Pity (Hatch 10 lần thứ 30 chắc chắn ra Mythic nổi bật).
  - **Monster Shop (đổi bằng vé 6★/7★):** không trang nào có danh sách này, nên chép từ màn hình Monster Shop trong
    game (giả lập Android trên máy người dùng, chụp qua ADB bằng [`tools/neo-shop-capture.ps1`](tools/neo-shop-capture.ps1))
    vào [`data/neo_shop.json`](data/neo_shop.json). Mỗi con chấm theo tier list: Mythic theo dạng thức tỉnh (shop bán
    tới khi đủ 4 bản), bản Shiny khác hệ tính như con gốc. Phần này không tự cập nhật.
  - **Mythic chỉ có 1 bản:** mỗi lần mua/roll chỉ nhận 1 bản (cần 4 bản mới thức tỉnh đủ), nên Mythic được chấm
    theo dạng 2 như mục "second forms" của tier list (dạng 2 mạnh gần bằng thức tỉnh, dùng được, hoặc yếu).
- **Đội người chơi dùng:** đội thật người chơi đăng trên diễn đàn ZigZaGame (chủ đề "Team building help" và PvP
  stories), nhận diện từ ảnh chụp màn hình đội bằng cách so từng ô với icon game của WarRoom, có kiểm tra bằng mắt;
  hiện ở trang chi tiết monster và đầu trang Dựng đội, kèm người đăng, ngày và link bài gốc. Lưu ở
  [`data/neo_teams.json`](data/neo_teams.json), cập nhật bằng tay với `python -m giftcode_finder.neo_teams`
  (skill `neo-teams` của Claude Code: `/neo-teams`).
- **Dựng đội** ([`…/#/neo/doi-hinh`](https://phanquochuyiuh.github.io/GiftCode-Finder/#/neo/doi-hinh)): gợi ý đội
  16 monster cho PvP (tổng cost ≤ 206, giới hạn Limited/Semi-Limited của mùa) hoặc PvE. Mỗi con có giá trị theo hạng
  tier list (quy đổi giữa các độ hiếm theo bảng của WarRoom) và có **đồng đội** đọc từ mô tả kỹ năng trong dữ liệu
  game: con nào thiếu đồng đội bắt buộc ("Usable only if … Vanillawhelp …") chỉ tính 30% sức mạnh, trừ khi trong đội
  có con tự tạo ra được đồng đội đó ("adds 1 Vanillawhelp…"). Gợi ý tự động học từ đội người chơi dùng (con hay
  được dùng, cặp hay đi cùng nhau) và chỉ để tham khảo, đứng sau đội người chơi. Đội hiện thành
  lưới 16 ô như trong game; bấm một ô để xem lý do, đổi bằng con khác hợp luật, khoá con muốn giữ (rồi điền lại phần
  còn lại) hoặc loại con không muốn dùng. Có đội đề xuất (nút xem thêm, lọc theo hệ hoặc phe), ô dựng đội quanh 1–3
  con chủ lực, chế độ "chỉ con tôi có" (đánh dấu ở trang chi tiết, gõ từng con hoặc dán cả danh sách; chép danh sách
  để chuyển máy) kèm gợi ý con nên kiếm thêm, và nút mở đội trong WarRoom Squad Builder. Trang chi tiết monster có mục
  "Đồng đội": con bắt buộc, con giúp mạnh hơn và những con cần nó.
- **Tier list** ([`…/#/neo/tier-list`](https://phanquochuyiuh.github.io/GiftCode-Finder/#/neo/tier-list)):
  PvE và PvP cho Mythic, Legendary, Super Epic, Epic, theo tier list cộng đồng trên diễn đàn ZigZaGame.

Dữ liệu từ [wiki Neo Monsters trên Fandom](https://neomonsters.fandom.com/) (do cộng đồng viết: chỉ số cấp 1/tối đa,
tiến hoá, cách lấy) và [Neo Monsters WarRoom](https://neo-monsters-warroom.pages.dev/) (trang cộng đồng dựng từ dữ liệu
game: kỹ năng, hệ, cost, loài, phe, cost khi bật Secret Skill, giới hạn PvP mùa hiện tại, ảnh, các monster mới
wiki chưa có, và vai trò (Combo, Disruption…) / HP Boost theo tier list diễn đàn). Hệ, cost và số thứ tự theo dữ liệu game khi hai nguồn khác nhau. Tier list từ
[chủ đề tier list](https://www.neomonstersforum.com/t/26946) trên diễn đàn ZigZaGame,
dựng lại mỗi lần chạy và lưu ở [`data/neo.json`](data/neo.json). Cấu hình ở
[`config/neo.yaml`](config/neo.yaml). Neo Monsters **không có hệ thống giftcode** (Facebook chính thức
và diễn đàn của ZigZaGame không đăng code; các trang "code Neo Monsters" khác không rõ nguồn), nên game
này không có trong bảng code.

(Bảng bên dưới cũng tự cập nhật, dùng được ngay cả khi chưa bật trang web.)

## Code hiện có

<!-- GIFTCODES:START -->
### Wuthering Waves — 1 code

| Code | Sự kiện | Hết hạn | Thấy lần đầu |
|---|---|---|---|
| `WUTHERINGGIFT` | 50 Astrite, two Premium Resonance Potions, two Medium Revival Inhalers, a Medium Energy Bag, and 10k Shell Credits | — | 23/10/2026 |

Sao chép tất cả:

```text
WUTHERINGGIFT
```

Nguồn: [Threads chính thức (@wutheringwaves)](https://www.threads.com/@wutheringwaves), [Discord chính thức](https://discord.com/channels/1559172573277978645/1562734086508777492), [Nhập tay (livestream phiên bản)](https://www.threads.com/@wutheringwaves), [PCGamesN](https://www.pcgamesn.com/wuthering-waves/codes), [Pocket Tactics](https://www.pockettactics.com/wuthering-waves/codes)
Cách nhập: Trong game (cần Union Level 2): Terminal (Esc) → Cài đặt → Other Settings → Redemption/Redeem → nhập code → Confirm. Quà gửi vào hộp thư.

_Code thay đổi lần cuối: 14/12/2026 10:46 (giờ Việt Nam)._
<!-- GIFTCODES:END -->

## Cách hoạt động

1. Workflow [`Lấy giftcode`](.github/workflows/scrape.yml) chạy nhiều lần mỗi ngày (và mỗi khi sửa cấu hình).
2. Nó đọc [`config/sources.yaml`](config/sources.yaml), tải từng trang nguồn và lấy code ra.
   Một game có thể có nhiều nguồn, code trùng giữa các nguồn được gộp lại.
3. Kết quả gộp với lịch sử trong [`data/codes.json`](data/codes.json): code mới được ghi ngày
   phát hiện (hiện nhãn **MỚI** trong 3 ngày) và luôn nằm **trên cùng**; code bị gỡ khỏi trang nguồn
   chuyển sang mục "code cũ". Code có hạn dùng thì trang web **đếm ngược** đến lúc hết hạn.
   Sự kiện mà trang nguồn chỉ hiện mã khi đăng nhập (🔒) vẫn được báo trong danh sách, kèm nút
   *Nhận code*; khi nguồn khác đăng mã của sự kiện đó, hai bên được ghép lại thành một dòng.
4. Cùng lúc đó, bài patch notes TFT mới (nếu có) được đọc và tách thành từng thay đổi
   (bài mới nhất được đọc lại vài giờ một lần để lấy bản vá B).
5. Trang web được dựng lại và đăng lên GitHub Pages; bảng code ở README này cũng được cập nhật
   (chỉ commit khi danh sách code hoặc dữ liệu TFT thay đổi).

Nếu một trang nguồn bị lỗi (sập, đổi giao diện), code cũ của nguồn đó vẫn được giữ và trang web
hiện cảnh báo, chứ không xoá sạch danh sách.

### Mỗi game lấy code từ đâu?

**Wuthering Waves** (code dùng chung mọi server):

| Nguồn | Lấy được gì |
|---|---|
| [Threads chính thức @wutheringwaves](https://www.threads.com/@wutheringwaves) | Bài đăng code của Kuro Games (cùng nội dung bài trên X và Discord), gồm **3 code livestream** của buổi *Preview Special Broadcast* cuối mỗi phiên bản, kèm **giờ hết hạn chính xác** để trang web đếm ngược — code livestream thường chỉ dùng được khoảng 2 ngày. Khi chưa đăng nhập, Threads chỉ cho xem vài bài mới nhất, nên hệ thống quét đều đặn (nhiều lần mỗi ngày) và giữ code đã thấy đến đúng lúc hết hạn |
| [PCGamesN](https://www.pcgamesn.com/wuthering-waves/codes), [Pocket Tactics](https://www.pockettactics.com/wuthering-waves/codes) | Bảng code còn hạn (cả code dùng lâu dài như `WUTHERINGGIFT`) kèm phần thưởng; hai nguồn dự phòng cho nhau |
| Discord chính thức (tuỳ chọn) | Đọc kênh thông báo bằng bot của bạn — xem [mục Discord](#tuỳ-chọn-đọc-kênh-discord-chính-thức) |

Bài của thegioididong.com không dùng được vì trang này chặn máy chủ GitHub; X (Twitter) bắt đăng
nhập nên cũng không đọc được.

**Strinova** (đang ẩn khỏi trang web và README bằng `hidden: true` trong
[`config/sources.yaml`](config/sources.yaml); code vẫn được lấy và lưu, xoá dòng đó để hiện lại):

| Nguồn | Lấy được gì |
|---|---|
| [Bài *Hướng dẫn nhập giftcode Strinova VN*](https://strinova.zoneplay.vn/huong-dan/huong-dan-nhap-giftcode-strinova-vn) | Danh sách code công khai do Gzone đăng |
| [Gzone Care](https://zoneplay.vn/care/game/367) | Danh sách sự kiện giftcode. Gzone **chỉ hiện mã khi đã đăng nhập**, nên không có token thì trang web liệt kê sự kiện kèm link *Nhận code*; có token thì tự lấy mã |

## Cài đặt một lần

1. **Bật trang web:** vào **Settings → Pages**, mục *Build and deployment → Source* chọn
   **GitHub Actions**.
2. Vào tab **Actions → Lấy giftcode → Run workflow** để chạy lần đầu (sau đó nó tự chạy nhiều lần mỗi ngày).
3. Mở https://phanquochuyiuh.github.io/GiftCode-Finder/ — nên lưu link này ra màn hình chính
   điện thoại.

Muốn lấy code ngay không chờ lịch: bấm **Quét lại ngay** trên trang web (mở trang Actions),
rồi **Run workflow**.

> GitHub tự tạm dừng lịch chạy của repo public nếu repo không có hoạt động nào trong 60 ngày.
> Khi đó vào **Actions → Lấy giftcode → Enable workflow** để bật lại.

### (Tuỳ chọn) Cho phép tự lấy mã trên Gzone Care

Trang Gzone Care chỉ trả mã cho tài khoản đã đăng nhập. Nếu muốn hệ thống tự lấy mã của các sự
kiện mới (kể cả trước khi Gzone đăng bài hướng dẫn):

1. Đăng nhập https://zoneplay.vn trên máy tính, nhấn **F12 → Console**, gõ
   `localStorage.access_token` rồi Enter, sao chép chuỗi hiện ra (bỏ dấu nháy).
2. Vào **Settings → Secrets and variables → Actions → New repository secret**, đặt tên
   `ZONEPLAY_ACCESS_TOKEN`, dán chuỗi vừa chép.
3. Chạy lại workflow.

Lưu ý:

- Token là phiên đăng nhập tài khoản Gzone của bạn. Secret của GitHub được mã hoá và bị che
  trong log, nhưng chỉ nên dùng nếu bạn chấp nhận điều đó.
- Hệ thống chỉ lấy và đăng công khai **giftcode chung** (mọi người dùng chung một mã). Giftcode
  riêng/voucher gắn với tài khoản chỉ được liệt kê kèm link, không bao giờ bị lấy hay đăng lên web.
- Khi token hết hạn, trang web hiện cảnh báo của nguồn Gzone Care; code đã lấy trước đó vẫn được
  giữ. Lặp lại bước 1–2 để cập nhật token.

### (Tuỳ chọn) Đọc kênh Discord chính thức

Bot không tự vào được server chính thức của game. Còn đọc Discord bằng tài khoản cá nhân
(self-bot, token người dùng) thì **vi phạm điều khoản của Discord và có thể bị khoá tài khoản**,
nên hệ thống không làm cách đó. Cách hợp lệ là dùng tính năng *Theo dõi* (Follow) của Discord:
bài trong kênh thông báo chính thức tự được đăng lại sang một kênh trong server của bạn, rồi bot
của bạn đọc kênh đó.

1. **Tạo server riêng** (nếu chưa có): trong Discord bấm **+** → *Tạo của riêng tôi*, rồi tạo
   một kênh chữ, ví dụ `#wuwa-code`.
2. **Theo dõi kênh chính thức:** vào server Wuthering Waves chính thức, mở kênh thông báo nơi
   Kuro đăng code. Bấm nút **Theo dõi** ở đầu kênh, chọn server và kênh `#wuwa-code` của bạn. Từ
   đó, bài mới của kênh chính thức tự hiện trong kênh của bạn. (Kênh nào không có nút *Theo dõi*
   thì không dùng được cách này.)
3. **Tạo bot:** vào https://discord.com/developers/applications → *New Application* → mục
   **Bot**: bấm *Reset Token* rồi sao chép token (chỉ hiện một lần); bật **Message Content
   Intent** (mục *Privileged Gateway Intents*) rồi *Save Changes*.
4. **Mời bot vào server của bạn:** mục **OAuth2 → URL Generator**, tích *bot*, chọn quyền
   *View Channels* và *Read Message History*, mở link vừa tạo và chọn server của bạn.
5. **Lưu token vào GitHub:** *Settings → Secrets and variables → Actions → New repository
   secret*, đặt tên `DISCORD_BOT_TOKEN`, dán token.
6. **Khai báo kênh:** trong Discord, chuột phải kênh `#wuwa-code` → *Sao chép liên kết kênh*
   (dạng `https://discord.com/channels/<số>/<số>`). Trong [`config/sources.yaml`](config/sources.yaml),
   thay `url` ở nguồn `discord` của Wuthering Waves bằng link vừa chép.

Bot chỉ đọc kênh trong server của bạn, không gửi gì. Nếu có lỗi (sai token, thiếu quyền, chưa bật
Message Content Intent), trang web hiện cảnh báo kèm cách sửa ở dòng nguồn Discord.

## Thêm game hoặc trang nguồn

Mọi thứ nằm trong [`config/sources.yaml`](config/sources.yaml).

**Game khác trên Gzone** — đổi số id trong link Care:

```yaml
  - id: ten-game
    name: Tên Game
    colors: ["#ff4f9a", "#7c4dff", "#ffd166"]  # màu thẻ game trên web (tuỳ chọn)
    # hidden: true    # ẩn game khỏi trang web và README, vẫn lấy và lưu code (tuỳ chọn)
    sources:
      - id: gzone
        name: Gzone Care (zoneplay.vn)
        type: zoneplay
        url: https://zoneplay.vn/care/game/<id>
```

**Trang bất kỳ, lấy bằng CSS selector** (ví dụ bài hướng dẫn giftcode của game):

```yaml
      - id: huong-dan
        name: Bài hướng dẫn giftcode
        type: html
        url: https://example.com/giftcode
        code: "#article li"         # phần tử chứa code
        # item: ".giftcode-item"    # hoặc: khối chứa một code, rồi code/reward/expires bên trong
        # reward: ".reward"         # phần thưởng (tuỳ chọn)
        # expires: ".expired"       # hạn dùng (tuỳ chọn)
        # attr: data-clipboard-text # lấy code từ thuộc tính thay vì chữ
        # render: true              # trang dựng bằng JavaScript -> dùng trình duyệt headless
```

**Trang Threads của nhà phát hành** (đọc bài đăng có code và giờ hết hạn):

```yaml
      - id: threads
        name: Threads chính thức
        type: threads
        url: https://www.threads.com/@<tên tài khoản>
```

**Kênh Discord** (cần bot, xem [mục Discord](#tuỳ-chọn-đọc-kênh-discord-chính-thức)):

```yaml
      - id: discord
        name: Discord chính thức
        type: discord
        url: https://discord.com/channels/<id server>/<id kênh>
        # token_env: DISCORD_BOT_TOKEN  # tên secret chứa token bot
        # limit: 50                     # số tin nhắn gần nhất được đọc
```

Với hai loại này, code là chữ in hoa nằm trong `[ ]`, `` `...` ``, `**...**` hoặc đứng riêng một
dòng của bài nói về code; hạn dùng là ngày giờ sau chữ *valid until*, *expires*, *hết hạn*...
(hiểu cả múi giờ như `(PT)`, `UTC+8`). Bài đã quá hạn bị bỏ qua.

**Trang bài viết, lấy bằng regex:**

```yaml
      - id: blog
        type: regex
        url: https://example.com/bai-viet-giftcode
        pattern: 'Code:\s*(?P<code>[A-Z0-9]+)\s*-\s*(?P<reward>[^\n]+)'
```

**API JSON:**

```yaml
      - id: api
        type: json
        url: https://api.example.com/giftcodes?game=1
        items: data.list            # đường dẫn tới mảng code (bỏ trống = tự tìm)
        code: code                  # tên trường chứa code
        reward: description
```

Xem chú thích đầu file cấu hình để biết thêm tuỳ chọn (`headers`, `exclude`, `code_pattern`,
`allow_empty`, ...).

### Tìm selector cho trang mới

```bash
python -m giftcode_finder inspect https://example.com/giftcode            # trang HTML thường
python -m giftcode_finder inspect https://example.com/giftcode --render   # trang dùng JavaScript
python -m giftcode_finder inspect <url> --click 'text="Nhận code"'        # bấm nút rồi xem trang gọi API gì
python -m giftcode_finder inspect <url> --grep giftcode                   # tìm chữ trong file JS của trang
```

Lệnh này in các giá trị trông giống giftcode kèm CSS selector của chúng, các URL API và (khi
render) các response JSON mà trang tải về. Trên GitHub, chạy workflow với ô **Chẩn đoán** được
tích (và tham số thêm cho `inspect` nếu cần) để xem kết quả này trong log.

## Chạy trên máy

```bash
pip install -r requirements-dev.txt
python -m giftcode_finder run --dry-run   # chỉ in code, không ghi file
python -m giftcode_finder run             # cập nhật data/, README và dựng web vào _site/
python -m giftcode_finder tft --show 10   # thử đọc patch notes TFT (không ghi file)
python -m pytest                          # chạy test
```

Mở `_site/index.html` để xem trang web. Nguồn có `render: true`, nguồn Threads (và
`inspect --render`) cần thêm `pip install playwright && playwright install chromium`.
