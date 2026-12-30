---
name: git-stacked-prs
description: `堆叠PR` 落地一叠相互依赖的 GitHub PR（A ← B ← C，各自基于下一层），或合并一个 base 指向另一个开放 PR 分支的 PR 时使用；用户提到 stacked PRs、PR stack、dependent PRs、顺序合并多个相关 PR 时也用。
---

# 用官方栈能力落地 GitHub PR 栈

通过 GitHub 原生 stack 对象和 `gh stack merge` 落地依赖链上的 PR。不要用 `gh pr merge` 配合 `gh pr edit` 逐个合并再改 base 来模仿栈语义。

## 要求原生栈支持

改动 GitHub 状态前先运行 `gh stack --version`。官方扩展或服务端栈能力不可用时直接停止，不要退回逐个人工合并、逐个改 base 的做法。GitHub 栈要求所有 head 分支位于同一仓库，遇到跨 fork 依赖链时直接停止。

使用干净且专用的 worktree。获取当前 PR 元数据和精确的 head OID，不要相信分支名或更早的报告：

```sh
gh pr view <pr> --json number,author,baseRefName,baseRefOid,headRefName,headRefOid,isCrossRepository,state,isDraft,reviewDecision,mergeStateStatus,statusCheckRollup
```

对每条疑似依赖链中至少一个 PR 查询 `PullRequest.stack` 与 `stackEntry.position`；判断栈归属以这个官方 GitHub 对象为准，不能只靠 base 分支推断。`size` 超出单页返回时对 `entries` 分页：

```sh
gh api graphql -F owner=<owner> -F name=<repo> -F number=<pr> -f query='
query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) {
    pullRequest(number: $number) {
      number
      author { login }
      baseRefName
      headRefName
      stackEntry { position }
      stack {
        number
        baseRefName
        size
        entries(first: 100) {
          nodes {
            position
            pullRequest { number author { login } baseRefName headRefName state isDraft }
          }
        }
      }
    }
  }
}'
```

根据实时的 PR base 确定自底向上的期望顺序：最底层指向主干，每个更高层指向紧邻其下的 head 分支。

## 关联缺失的栈成员

先把已有的栈条目与期望链对比。已有栈可能只是要求链的一个保序子集；出现多个栈编号、存在意外条目或顺序冲突时，必须先征求用户意见，再做任何改动。

任一依赖 PR 尚未进入该官方栈时：

1. 精确比较每个 `author.login`。
2. 作者全部一致时，按自底向上顺序自动关联：

```sh
gh stack link --base <trunk> <bottom-pr> <next-pr> ... <top-pr>
```

3. 作者不一致或作者信息不可用时，先询问用户是否关联，再改动 GitHub 状态。
4. 重新查询 GraphQL，并要求只有一个栈编号、期望的主干、完整的 PR 集合，以及期望的位置与 base 链。

绝不要自动解散、重排或重建已有栈；`gh stack link` 是增量操作，已合并或已入队的条目无法推出栈。

## 只在必要时刷新

不要因为存在刷新机制就去改写分支。当实时合并状态或仓库规则要求更新主干时，选择以下任一种允许的历史：

- **原生级联 rebase：** 本地未跟踪该栈时，用 `gh stack checkout <pr-or-stack>` 检出远端栈，再运行 `gh stack sync`。该命令可能对每个活动层做 rebase 和带 lease 保护的强推，且发生在本地验证之前。立即检查被改写的范围，对每个受影响层运行相应检查，检查通过前不要合并、也不要声称已就绪。sync 检测到 rebase 冲突时，用 `gh stack rebase` 解决并验证，再用 `gh stack push` 发布。若 checkout 或 sync 报告本地与远端的栈组成不一致，取消并向用户确认，不要自动删除或重建远端栈。
- **增量 merge-forward：** 把主干合并进最底层的受影响分支，再按自底向上顺序把每个更新后的父分支传播进子分支，然后正常推送。合并进行中若 base 前进，先保住该检查点，再合并更新的 tip。

评审之后允许任何历史改写，但它会使 commit OID 的假定失效。推送后要重新获取精确 head，并重新核对未解决的评审线程、批准状态、可合并性与检查结果。绝不使用裸 `--force`，也不要覆盖并发推进的远端 head。

## 合并前预检

合并前立即重新查询官方栈。要求每个选中 PR 都是 open、非 draft、顺序符合预期，并满足仓库的评审与检查要求。每个 PR 的状态要独立判断；顶层就绪不能证明其依赖也已就绪。

“落地整个栈”指选中整个栈。部分落地必须给出明确的边界 PR，并包含从最底层到该边界的每一层。

## 通过栈 API 合并

按官方栈编号合并整个栈：

```sh
gh stack merge <stack-number> --yes --merge
```

对明确要求的部分落地，合并到边界 PR 为止：

```sh
gh stack merge <boundary-pr> --yes --merge
```

不要传 `--delete-branch`，不要手工改依赖方 base，也不要发逐 PR 合并命令。GitHub 自底向上合并选中范围，并对剩余上层做改 base 或 rebase。直接合并栈是全有或全无；主干使用 merge queue 时，GitHub 把选中范围一起入队，但可能分几组落地。

不要绕过合并要求。原生合并报告阻塞项时，在所属 PR 上排查并解决，或停下来上报；绝不退回 `gh pr merge`。

## 验证落地结果

等待每个选中 PR 报告 `MERGED`；入队请求不等于已完成落地：

```sh
gh pr view <pr> --json number,state,mergedAt,mergeCommit,baseRefName,headRefName
```

部分落地后要重新查询官方栈，确认每个剩余 PR 仍按期望顺序关联，并指向栈主干或其下一层。由于 GitHub 可能对剩余层做过 rebase，需重新检查当前 head、评审状态与 CI。

只有在对应 PR 报告 `MERGED` 之后，才在单独的收尾步骤里删除分支。删除每个分支前，要求 GitHub 报告没有开放 PR 仍以它为 base：

```sh
gh pr list --state open --base <branch> --json number --jq length
```

结果不是 `0` 就阻止删除。

## 检查清单

- [ ] 原生 `gh stack` 支持可用；所有 PR 分支都在同一仓库。
- [ ] 依据实时 PR base 与精确 head 建立了唯一一条自底向上的依赖链。
- [ ] GraphQL 报告唯一一个官方栈，主干、条目与顺序均符合预期；符合同作者条件的未入栈链已自动关联。
- [ ] 被改写的层都通过了相应验证，并在其后重新核对评审线程、批准、可合并性与检查。
- [ ] 整个栈，或明确限定的前缀，均通过 `gh stack merge --yes --merge` 提交。
- [ ] 每个选中 PR 都报告 `MERGED`；剩余上层仍构成期望的官方栈。
- [ ] 分支删除只在确认已合并且无依赖方之后进行。

---

Adapted from `deepseek-ai/deepseek-harness` (`.agents/skills/dsh-merging-stacked-prs/SKILL.md`), MIT License.
