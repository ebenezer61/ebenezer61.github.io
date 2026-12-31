import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

rng = np.random.default_rng(7)
plt.rcParams["font.family"] = "DejaVu Sans"

# ---------- 例 1：tell 版 vs show 版（同一份資料） ----------
# 150 檔的模型分配，第一名 1.72%，門檻 1.5%，只有它過
alloc = np.sort(rng.gamma(2.0, 0.35, 149))[::-1]
alloc = alloc / alloc.sum() * 98.28
alloc = np.concatenate([[1.72], alloc])
threshold = 1.5

fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
# tell：標題寫完結論，圖變裝飾
ax = axes[0]
ax.bar(range(150), alloc, color="#888")
ax.axhline(threshold, color="gold", ls="--")
ax.set_title("Stock A barely passes: 1.72% vs 1.5% threshold,\nso the rule puts 99% in it", fontsize=10)
ax.set_xlabel("rank"); ax.set_ylabel("model allocation (%)")
# show：只留標籤，顏色和留白說話
ax = axes[1]
colors = ["#4da3ff"] + ["#666"] * 149
ax.bar(range(150), alloc, color=colors)
ax.axhline(threshold, color="gold", ls="--", lw=1)
ax.text(148, threshold + 0.04, "1.5%", ha="right", fontsize=9, color="#b8860b")
ax.text(0, 1.78, "1.72%", ha="center", fontsize=9)
ax.set_title("Model allocation (%)", fontsize=10)
ax.set_xlabel("rank")
for a in axes:
    a.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig("ex1_tell_vs_show.png", dpi=150)

# ---------- 例 2：放大用面積說，不用字 ----------
fig, axes = plt.subplots(2, 1, figsize=(8, 4.6), sharex=True,
                         gridspec_kw={"hspace": 0.45})
ax = axes[0]
ax.bar(range(150), alloc, color=colors)
ax.axhline(threshold, color="gold", ls="--", lw=1)
ax.set_ylabel("model (%)"); ax.set_title("Model gives it 1.72% — rule holds 99%", fontsize=10, loc="left")
ax = axes[1]
holding = np.zeros(150); holding[0] = 99
ax.bar(range(150), holding, color=colors)
ax.set_ylabel("holding (%)"); ax.set_xlabel("rank")
for a in axes:
    a.spines[["top", "right"]].set_visible(False)
fig.savefig("ex2_amplification.png", dpi=150)

# ---------- 例 3：因素位置點，名次自己說 ----------
factors = ["margin", "volatility", "foreign", "revenue", "trust"]
ranks   = [2, 4, 1, 12, 38]          # 精測在 150 檔中的名次（示意）
fig, axes = plt.subplots(1, 5, figsize=(11, 2.6), sharey=True)
for ax, name, r in zip(axes, factors, ranks):
    others = rng.beta(2, 5, 149)     # 其他 149 檔的分佈
    ax.scatter(others, rng.normal(0, 0.06, 149), s=6, color="#999", alpha=.6)
    x = 1 - r / 150
    ax.scatter([x], [0], s=70, color="#4da3ff", zorder=3)
    ax.set_title(f"{name}\n{r}/150", fontsize=10)
    ax.set_yticks([]); ax.set_xlim(0, 1)
    ax.spines[["top", "right", "left"]].set_visible(False)
fig.suptitle("Where this stock sits, factor by factor", fontsize=11)
fig.tight_layout(); fig.savefig("ex3_factor_positions.png", dpi=150)
print("done")

