# -*- coding: utf-8 -*-
"""Stage B: S1 threshold semantic audit (read-only; no database changes).

Outputs:
  corpus/audit/threshold_semantics/S1_threshold_semantic_audit.csv
  corpus/audit/threshold_semantics/S1_threshold_semantic_audit.md
Run: python make_s1_semantic_audit.py
"""
import csv, os

HERE = os.path.dirname(os.path.abspath(__file__))
REC = os.path.normpath(os.path.join(HERE, "..", ".."))
SRC = os.path.join(REC, "corpus", "extraction", "S1_S4", "S1_threshold_candidates.csv")
OUT = os.path.join(REC, "corpus", "audit", "threshold_semantics")
os.makedirs(OUT, exist_ok=True)

# Analysis per candidate (static, derived from the Appendix B page and full-document search 2026-12-22)
A = {
 "S1-T01": {
   "metric_issue": "『枯鞘率』未注明按株（株率）还是按丛（丛率）计；S4 同时出现『枯鞘丛率』与『枯鞘株率』，说明两者不能混用",
   "semantic_interpretation": "育秧期一代常规中稻『枯鞘率 5%～6%』；区间值，无显式比较词；未说明是株率还是丛率",
   "ruling_code": "not_usable_pending_comparator_range_and_metric_basis",
   "ruling_summary": "保留区间与品种条件；比较关系、区间触发语义、枯鞘率基数三者未决；不可用",
   "activation_blockers": "无显式比较词；区间触发语义未定；枯鞘率株/丛基数未注明",
   "next_evidence_needed": "标准条文/官方释义明确比较词与区间触发规则；明确枯鞘率调查基数（株率或丛率）",
 },
 "S1-T02": {
   "metric_issue": "同 T01，枯鞘率株/丛基数未注明",
   "semantic_interpretation": "育秧期一代杂交稻『枯鞘率 3%～5%』；区间值，无显式比较词",
   "ruling_code": "not_usable_pending_comparator_range_and_metric_basis",
   "ruling_summary": "保留区间与杂交稻条件；比较关系、区间触发语义、枯鞘率基数未决；不可用",
   "activation_blockers": "无显式比较词；区间触发语义未定；枯鞘率株/丛基数未注明",
   "next_evidence_needed": "同 T01",
 },
 "S1-T03": {
   "metric_issue": "同 T01；且『二代』是适用世代条件，尚未结构化为机器可判条件",
   "semantic_interpretation": "育秧期二化螟二代『枯鞘率 0.6%～1%』；区间值，无显式比较词；无品种限定",
   "ruling_code": "not_usable_pending_comparator_range_metric_and_generation",
   "ruling_summary": "保留区间与世代条件；比较关系、区间触发语义、枯鞘率基数、世代条件编码均未决；不可用",
   "activation_blockers": "无显式比较词；区间触发语义未定；枯鞘率株/丛基数未注明；『二代』条件未编码",
   "next_evidence_needed": "同 T01；并明确世代判定（卵孵化/发生期）作为前置条件",
 },
 "S1-T04": {
   "metric_issue": "『枯鞘率』未注明按株还是按丛；S4 的『枯鞘丛率 8%–10% 或枯鞘株率 3%』把两者并列，不能把 3.5% 当作明确可比的单一指标",
   "semantic_interpretation": "分蘖期二化螟『枯鞘率达 3.5%』：比较词『达』显式，按既有约定为 ≥；单值 3.5%；单位为 %（显式）",
   "ruling_code": "not_usable_pending_metric_basis",
   "ruling_summary": "比较符与数值、单位清楚；但枯鞘率缺少株/丛基数，不能确定测量口径；不可用",
   "activation_blockers": "枯鞘率株/丛基数未注明（唯一阻塞）",
   "next_evidence_needed": "标准条文/官方释义明确『枯鞘率』的调查单位（株率还是丛率）",
 },
 "S1-T05": {
   "metric_issue": "指标为『上代每公顷平均残留虫量』，单位头/公顷；非每百丛，不能与其他单位直接比较",
   "semantic_interpretation": "穗期二化螟为上代每公顷平均残留虫量 7 500 头以上（≥），且『当代卵孵化盛期与水稻破口期相吻合』；比较符『以上』显式，单位显式，数值单值",
   "ruling_code": "not_usable_pending_condition_encoding",
   "ruling_summary": "比较符、单位、数值清楚；物候条件必须与阈值同时满足（AND），当前只有条件文本、未结构化/未实现联合判定；不可用",
   "activation_blockers": "条件『当代卵孵化盛期与水稻破口期相吻合』需结构化为可判定条件并与阈值 AND；上代残留虫量调查方法未说明",
   "next_evidence_needed": "确定条件字段（阶段/事件）与联合判定规则；明确上代残留虫量调查口径",
 },
 "S1-T06": {
   "metric_issue": "单位头/百丛显式；靶标为『稻飞虱』群体（group），不能当作某一具体种的专属阈值",
   "semantic_interpretation": "分蘖盛期稻飞虱『每百丛 500 头』；表头列为『防治指标』，但单元格无任何显式比较词（无达/以上/超过）",
   "ruling_code": "not_usable_pending_comparator",
   "ruling_summary": "数值、单位、生育期清楚；无显式比较关系，不得擅自补 ≥；群体级阈值；不可用",
   "activation_blockers": "无显式比较词；群体阈值不得下推到具体种",
   "next_evidence_needed": "标准条文/官方释义明确该『防治指标』的比较关系（如达到/超过才防治）",
 },
 "S1-T07": {
   "metric_issue": "单位头/百丛显式；常规稻品种条件已记录；群体靶标限制同 T06",
   "semantic_interpretation": "穗期常规稻稻飞虱『每百丛 1 000 头』；无显式比较词",
   "ruling_code": "not_usable_pending_comparator",
   "ruling_summary": "数值、单位、品种/生育期条件清楚；无显式比较关系；不可用",
   "activation_blockers": "无显式比较词",
   "next_evidence_needed": "同 T06",
 },
 "S1-T08": {
   "metric_issue": "单位头/百丛显式；杂交稻品种条件已记录；群体靶标限制同 T06",
   "semantic_interpretation": "穗期杂交稻稻飞虱『每百丛 1 500 头』；无显式比较词",
   "ruling_code": "not_usable_pending_comparator",
   "ruling_summary": "数值、单位、品种/生育期条件清楚；无显式比较关系；不可用",
   "activation_blockers": "无显式比较词",
   "next_evidence_needed": "同 T06",
 },
 "S1-T09": {
   "metric_issue": "单位『个束尖/百丛』显式（『每百丛有 50 个束尖』）；指标为束尖数而非幼虫数",
   "semantic_interpretation": "分蘖及圆秆拔节期稻纵卷叶螟『每百丛有 50 个束尖』；“有”是描述性表述，无显式比较词",
   "ruling_code": "not_usable_pending_comparator",
   "ruling_summary": "数值与单位清楚；『有』不构成 ≥ 依据，无显式比较关系；不可用",
   "activation_blockers": "无显式比较词",
   "next_evidence_needed": "标准条文/官方释义明确该指标的触发比较关系",
 },
 "S1-T10": {
   "metric_issue": "『平均幼虫』未说明调查单位；原句前段『每百丛』属于前一指标（50 个束尖），本句未重复单位；DB unit 仍为 NULL、unit_status=unconfirmed；审计记录候选标准化单位头/亩（external_evidence_inferred），非 S1 原文 explicit",
   "semantic_interpretation": "穗期稻纵卷叶螟『平均幼虫过 10 000 头』：比较词『过』显式（字面 >），数值 10 000，unit_raw 只有『头』；单位不能从并列前句自动继承。2026-12-22 外部检索：多篇官方/植保技术文件平行句式作『亩平/亩/每667m²』；人工裁定 A 接受其为推定候选单位头/亩（external_evidence_inferred），不认定为 S1 原文明确记载",
   "ruling_code": "human_adjudicated_A_candidate_unit_external_evidence_inferred_not_activated",
   "ruling_summary": "S1 原文仅写『头』；人工裁定 A：外部证据支持候选标准化单位头/亩，保留原始单位头，候选单位仅记入审计记录（external_evidence_inferred）；DB unit 不写入、unit_status=unconfirmed、review_status=needs_review、threshold_usable=0；不据此激活",
   "activation_blockers": "单位仅为外部证据推定（非 explicit）；激活仍需设计 explicit vs external_evidence_inferred 状态表达并单独审核来源适用性、review_status=approved、unit_status 入库审核；不得因单位候选得到支持而激活",
   "next_evidence_needed": "后续若入库：先设计可区分 explicit 与 external_evidence_inferred 的状态表达，并单独审核外部来源对 S1 的适用性；当前 DB 保持只读",
 },
 "S1-T11": {
   "metric_issue": "『卷叶株率』以株为基数（原文『卷叶株率』），单位 % 显式；非 Pest24 24 类（稻蓟马不在检测类别中）",
   "semantic_interpretation": "育秧期秧苗 4 叶～5 叶时『卷叶株率达 10%～15%』：有显式『达』但右操作数是区间；可能是≥10%、落入10–15%、或随叶龄/地区在区间内取值，原文未说明",
   "ruling_code": "not_usable_pending_range_semantics",
   "ruling_summary": "叶龄条件 4～5 叶与区间 10%–15% 保留；比较语义/触发解释未决，不得按 value_low=10 单边界；不可用（且非 Pest24 类）",
   "activation_blockers": "区间触发语义未定；『达 10%～15%』需官方解释；非 Pest24 类不作为 24 类案例阈值",
   "next_evidence_needed": "标准条文/官方释义明确『达 10%～15%』触发规则；仅用于非 Pest24 扩展研究时需另立范围",
 },
 "S1-T12": {
   "metric_issue": "无指标、无数值、无单位；『大螟』仅出现在主要病虫害列名中",
   "semantic_interpretation": "分蘖-拔节期主要病虫害『二化螟、大螟』；防治指标文字只给二化螟，未给大螟数值",
   "ruling_code": "not_a_threshold_listing_only",
   "ruling_summary": "listing_only，不是阈值；不得给大螟分配数值；已在生育期映射中标 non_threshold_context",
   "activation_blockers": "无阈值记录",
   "next_evidence_needed": "无；保持排除",
 },
}

HEAD = ["threshold_id", "candidate_id", "pest_name_zh", "pest_species", "growth_stage", "variety_type",
        "pdf_page", "printed_page", "quote_verbatim", "value_low", "value_high", "value_raw",
        "unit_raw", "unit_normalized", "unit_status", "comparator_raw", "comparator_normalized",
        "metric_issue", "semantic_interpretation", "ruling_code", "ruling_summary",
        "activation_blockers", "usable_recommended", "next_evidence_needed"]


def main():
    rows = list(csv.DictReader(open(SRC, encoding="utf-8-sig")))
    out = []
    for i, r in enumerate(rows, 1):
        cid = r["candidate_id"]
        a = A[cid]
        out.append({
            "threshold_id": i, "candidate_id": cid, "pest_name_zh": r["pest_name_zh"],
            "pest_species": r.get("pest_species", ""), "growth_stage": r["growth_stage"],
            "variety_type": r["variety_type"], "pdf_page": r["pdf_page"], "printed_page": r["printed_page"],
            "quote_verbatim": r["quote"], "value_low": r["value_low"], "value_high": r["value_high"],
            "value_raw": r["value_raw"], "unit_raw": r["unit_raw"], "unit_normalized": r["unit"],
            "unit_status": r["unit_status"], "comparator_raw": r["comparator_raw"],
            "comparator_normalized": r["comparator_normalized"],
            "metric_issue": a["metric_issue"], "semantic_interpretation": a["semantic_interpretation"],
            "ruling_code": a["ruling_code"], "ruling_summary": a["ruling_summary"],
            "activation_blockers": a["activation_blockers"], "usable_recommended": "0",
            "next_evidence_needed": a["next_evidence_needed"],
        })
    with open(os.path.join(OUT, "S1_threshold_semantic_audit.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=HEAD); w.writeheader(); w.writerows(out)

    # ---------------- markdown ----------------
    lines = [
        "# 阶段 B：S1 阈值语义审计（只读，不改库）", "",
        "- 日期：2026-12-22；对象：S1 NY/T 4298—2023 附录 B 表 B.1（**资料性附录**），PDF p.8 / 印刷 p.5。",
        "- 依据：`corpus/extraction/S1_S4/S1_threshold_candidates.csv` 与原页渲染 `S1_p8_page.png` / `S1_p8_table.png`；逐行结果见 `S1_threshold_semantic_audit.csv`。",
        "- 范围：只做原文证据审查与语义裁定建议；**未修改 qam7_corpus.sqlite、未改任何 threshold_usable（仍全为 0）、未生成案例、未启动三智能体**。",
        "- 证据强度说明：附录 B 标题为『（资料性）』，即资料性附录而非规范性条款；其表格列头『防治指标』与单元格文字不构成可执行比较规则，凡未显式写出的比较关系/单位/区间语义均不补全。", "",
        "## 0. 结论摘要", "",
        "**12 条中 0 条建议置 `threshold_usable=1`。** 按 D9/D10 的闸门，`usable=1` 必须同时满足：review_status=approved、comparator_normalized 显式且在词表、value_low 非空、unit_status=explicit；此外本审计还要求指标口径无歧义、条件可机器判定。逐条阻塞点如下：", "",
        "| id | candidate | 害虫 | 生育期/品种 | 数值 | comparator | unit | 裁定 | 主要阻塞 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    short = {
        "S1-T01": ("区间 5–6%", "NULL（无显式词）", "% 显式", "不可用", "比较词/区间语义/枯鞘率基数"),
        "S1-T02": ("区间 3–5%", "NULL（无显式词）", "% 显式", "不可用", "比较词/区间语义/枯鞘率基数"),
        "S1-T03": ("区间 0.6–1%", "NULL（无显式词）", "% 显式", "不可用", "比较词/区间语义/枯鞘率基数/二代条件"),
        "S1-T04": ("3.5%", "达 → ≥", "% 显式", "不可用", "枯鞘率株/丛基数未注明"),
        "S1-T05": ("7500", "以上 → ≥", "头/公顷 显式", "不可用", "物候条件未结构化（AND）"),
        "S1-T06": ("500", "NULL（无显式词）", "头/百丛 显式", "不可用", "无显式比较词；群体阈值"),
        "S1-T07": ("1000", "NULL（无显式词）", "头/百丛 显式", "不可用", "无显式比较词"),
        "S1-T08": ("1500", "NULL（无显式词）", "头/百丛 显式", "不可用", "无显式比较词"),
        "S1-T09": ("50", "NULL（无显式词）", "个束尖/百丛 显式", "不可用", "『有』非比较词"),
        "S1-T10": ("10000", "过 → >", "头（unit NULL，unconfirmed；审计候选头/亩）", "不可用（候选头/亩：external_evidence_inferred）", "单位仅外部推定；不据此激活"),
        "S1-T11": ("区间 10–15%", "达（候选）", "% 显式", "不可用", "区间触发语义未定；非 Pest24 类"),
        "S1-T12": ("—", "—", "—", "不可用（listing_only）", "无阈值"),
    }
    for o in out:
        s = short[o["candidate_id"]]
        gs = o["growth_stage"] + ("/" + o["variety_type"] if o["variety_type"] else "")
        lines.append(f"| {o['threshold_id']} | {o['candidate_id']} | {o['pest_name_zh']} | {gs} | {s[0]} | {s[1]} | {s[2]} | {s[3]} | {s[4]} |")
    lines += ["", "## 1. T10：单位证据（优先项）", "",
              "- 原文（PDF p.8 / 印刷 p.5）：`分蘖及圆秆拔节期每百丛有 50 个束尖，穗期平均幼虫过 10 000 头`。",
              "- 核对：比较词原文为『过』（非『达』），按字面取 `>` 是候选事实；数值 10 000 明确；但本句只写『头』，**没有重复『每百丛』**。",
              "- S1 全文检索（PDF 9 页，含附录 A 小麦、附录 B 水稻）：『百丛』『束尖』仅出现在 p.8；正文 p.4–6 无调查方法/单位定义；附录 B 为资料性附录，表后无脚注、无单位说明。",
              "- 语义分析：前句『每百丛有 50 个束尖』是稻纵卷叶螟另一指标（束尖数），其单位属于前一指标；不能把后句『平均幼虫』自动继承为头/百丛；也不能把『头』规范化为头/百丛或头/亩。",
              "- **裁定**：`unit_raw=头`、`unit_normalized=NULL`、`unit_status=unconfirmed`、`comparator_normalized=>`（候选）、`threshold_usable=0`；维持 `review_status=needs_review`。",
              "- 外部证据（2026-12-22）：多篇官方/植保技术文件以「亩平/亩/每667m²」表述同一平行指标（见 `T10_T11_external_evidence_search.md`），作为强外部旁证，**非 S1 直接释义**。",
              "- **人工裁定（王文杰，2026-12-22）：A——接受外部旁证，将 `头/亩` 纳入 T10 的候选标准化单位**；这是有严格边界的 A：仅作为有外部证据支持的推定单位（`external_evidence_inferred`），不认定为 S1 原文明确记载的单位。`unit_raw=头` 不变；`unit` 暂不写入数据库，仅审计记录增加候选值 `头/亩`；`unit_status` 审计层标记外部证据推定、不冒充 `explicit`；`comparator=>` 维持；`review_status` 保持待审核；`threshold_usable=0`。",
              "- 最终审计结论：外部证据支持将「头/亩」作为候选标准化单位，但 S1 原文未明确记载该单位，故保留原始单位「头」，候选单位仅用于审计记录，不据此激活阈值。", "",
              "## 2. T11：区间触发语义（优先项）", "",
              "- 原文（p.8）：`当秧苗 4 叶～5 叶，卷叶株率达 10%～15%`。",
              "- 条件：秧苗 4～5 叶（叶龄条件，文本可保留但尚未结构化）；指标为卷叶株率（株基），单位 % 显式；区间 10%～15% 保留上下界。",
              "- 三种可能解释（原文均未支持，不能任选）：(a) 达到/≥ 下限 10% 即触发；(b) 落入 10%–15% 区间才触发；(c) 依叶龄/地区在区间内取具体值。",
              "- **裁定**：不得把 `value_low=10` 当作单一边界；`comparator_normalized` 的 `>=` 仅保留为候选；`threshold_usable=0`。且稻蓟马不在 Pest24 24 类中，不能进入 24 类检测案例的自动阈值。",
              "- 下一步：需标准条文/官方释义明确触发语义；若仅做 Pest24 24 类试点，保持排除。", "",
              "## 3. T06–T09：无显式比较词（优先项）", "",
              "四条单元格均位于列头『防治指标』下，但原文**均无**『达/超过/大于/以上/不低于』等比较词：", "",
              "| id | 原文 | 现有记录 | 裁定 |", "|---|---|---|---|",
              "| T06 | 分蘖盛期每百丛 500 头 | 数值 500、头/百丛、comparator=NULL | 保留 NULL；不可用；不得按『防治惯例』补 ≥ |",
              "| T07 | 穗期常规稻每百丛 1 000 头 | 数值 1000、常规稻、comparator=NULL | 保留 NULL；不可用 |",
              "| T08 | 穗期杂交稻每百丛 1 500 头 | 数值 1500、杂交稻、comparator=NULL | 保留 NULL；不可用 |",
              "| T09 | 分蘖及圆秆拔节期每百丛有 50 个束尖 | 数值 50、个束尖/百丛、comparator=NULL | 『有』非比较词；保留 NULL；不可用 |", "",
              "补充：T06–T08 靶标是群体『稻飞虱』，即使将来获得比较词，也只能作为群体级阈值，不得自动下推为褐飞虱/灰飞虱/白背飞虱的具体种阈值（与 D9/D14 一致）。", "",
              "## 4. T01–T05 与 T12（完整性审查）", "",
              "- **T01–T03**：原文为区间（5%～6%、3%～5%、0.6%～1%），无显式比较词；另『枯鞘率』未注明株率/丛率（S4 区分枯鞘丛率与枯鞘株率），基线口径不明确；T03 还带『二代』世代条件。→ 不可用；阻塞：比较词、区间语义、枯鞘率基数、（T03 世代条件）。",
              "- **T04**：『分蘖期二化螟枯鞘率达 3.5%』：『达』显式 → ≥；单值 3.5%、单位 % 显式；但枯鞘率未注明株/丛基数，不能与 S4 的丛率/株率混用。→ 不可用（唯一阻塞：指标基数）。",
              "- **T05**：『穗期二化螟为上代每公顷平均残留虫量 7 500 头以上，当代卵孵化盛期与水稻破口期相吻合』：比较词『以上』→ ≥、单位头/公顷显式、数值 7500；**物候条件必须与数量阈值同时满足（AND）**，当前仅为文本，未结构化、无联合判定。→ 不可用（阻塞：条件结构化与联合判定；另残留虫量调查口径未说明）。",
              "- **T12**：大螟仅在主要病虫害列名；指标文字只给二化螟；无数值。→ listing_only，非阈值；保持排除（生育期映射已标 non_threshold_context）。", "",
              "## 5. 与数据库的一致性", "",
              "- 当前 `qam7_corpus.sqlite` 中 12 条阈值全部 `review_status=needs_review`、`threshold_usable=0`；本次审查结论与其一致，**本次未改库**（SHA256 保持 `97bf547e609f…`）。",
              "- S4 的 11 条阈值候选仍只作背景，不进入 thresholds；不以本次 Stage B 审查替代 S2 来源整理或人工复审。",
              "- 激活前置（将来）：来源与原文复核 approved + comparator 显式且语义确定 + 单位 explicit + 指标口径明确 + 条件可机器判定（如适用）；缺一不可。", "",
              "## 6. 复核材料", "",
              "- 原页图片：`corpus/extraction/S1_S4/S1_p8_page.png`、`S1_p8_table.png`（PDF p.8，表 B.1）。",
              "- 逐行字段与裁定：`S1_threshold_semantic_audit.csv`（12 行，含原文引文、unit/comparator、blocker、next evidence）。"]
    open(os.path.join(OUT, "S1_threshold_semantic_audit.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("written", OUT, "rows", len(out))


if __name__ == "__main__":
    main()
