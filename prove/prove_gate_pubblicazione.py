"""Fail-closed release gate regression using the real embedded workflow JS."""
import json
import os
import shutil
import subprocess
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".github/workflows/pubblica-beta.yml"
HARNESS = r"""
const fs = require('node:fs')
const input = JSON.parse(fs.readFileSync(0, 'utf8'))
const sha = 'a'.repeat(40)
const branch = 'hardening/stabilita-1.7.x'
const repository = {id: 42, full_name: 'owner/MyCinema'}
const full = ['piano', 'windows', 'giro', 'web (schermate)', 'web (390)',
  'web (412)', 'risultati', 'android / apk', 'installer / windows',
  'installer / Aggiornamento dalla 1.7.9',
  'installer / Aggiornamento dalla 1.7.14',
  'installer / Aggiornamento dalla 1.8.0-beta.21']
const partial = full.slice(0, 7)
const run = (id, event) => ({id, event, head_sha: sha, head_branch: branch,
  path: '.github/workflows/prove.yml', repository, head_repository: repository,
  status: 'completed', conclusion: 'success'})
const push = {...run(10, 'push'), ...input.push}
const manual = {...run(20, 'workflow_dispatch'), ...input.manual}
const jobs = (names) => names.map(name => ({name, status:'completed', conclusion:'success'}))
const packages = () => ['MyCinema-Installer', 'MyCinema-Android'].map(name =>
  ({name, expired:false, size_in_bytes:100}))
const releases = [
  {tag_name:'v1.8.0-beta.21', prerelease:true, published_at:'2026-12-19'},
  {tag_name:'v1.7.14', prerelease:false, published_at:'2026-12-18'}
]
if (input.rc) releases.unshift({tag_name:'v1.8.0-rc.1', prerelease:true, published_at:'2026-12-20'})
const rest = {
  actions: {
    listWorkflowRuns: async (args) => {
      if (args.workflow_id !== 'prove.yml' || args.branch !== branch || args.head_sha !== sha)
        throw Error('incorrect scope')
      return {data:{workflow_runs:args.event === 'push' ? [push] :
        input.noManual ? [] : [manual]}}
    },
    listWorkflowRunsForRepo: Symbol('all push'),
    listJobsForWorkflowRun: Symbol('jobs'),
    listWorkflowRunArtifacts: Symbol('artifacts')
  },
  issues:{listForRepo:Symbol('issues')},
  repos:{listReleases:Symbol('releases')}
}
const github = {rest, paginate:async (method, args) => {
  if (method === rest.actions.listWorkflowRunsForRepo) {
    if (args.event !== 'push' || args.head_sha !== sha || args.branch !== branch)
      throw Error('incorrect push scope')
    return input.otherPushFailed ? [push, {id:99, conclusion:'failure'}] : [push]
  }
  if (method === rest.issues.listForRepo) return input.critical ? [{title:'critical',labels:[]}] : []
  if (method === rest.repos.listReleases) return releases
  if (method === rest.actions.listJobsForWorkflowRun) {
    if (args.filter !== 'latest') throw Error('not latest attempt')
    let list = jobs(args.run_id === push.id && !input.fullPush ? partial : full)
    if (input.rc && !input.missingRC) list.push(...jobs(['installer / Aggiornamento dalla 1.8.0-rc.1']))
    if (input.missingJob) list = list.filter(j => j.name !== input.missingJob)
    if (input.badJob) list.find(j => j.name === input.badJob).conclusion = 'skipped'
    return list
  }
  if (method === rest.actions.listWorkflowRunArtifacts) {
    let list = args.run_id === push.id && !input.fullPush ? [] : packages()
    if (input.missingArtifact) list = list.filter(a => a.name !== input.missingArtifact)
    if (input.expired && list.length) list[0].expired = true
    if (input.duplicate && list.length) list.push({...list[0]})
    if (input.empty && list.length) list[0].size_in_bytes = 0
    return list
  }
  throw Error('unexpected API')
}}
const context = {repo:{owner:'owner',repo:'MyCinema'}, sha, ref:'refs/tags/v1.8.0-beta.22', runId:90}
const fakeRequire = (name) => {
  if (name !== 'node:fs') throw Error('unexpected require')
  return {readFileSync: path => path === 'core/versione.py' ? 'VERSIONE = "1.8.0-beta.22"\n' :
    '# Novità della versione 1.8.0-beta.22\n## COSA PROVARE\n**PC** **Telefono** **TV**\n## Problemi noti\n'}
}
const AsyncFunction = Object.getPrototypeOf(async function(){}).constructor
new AsyncFunction('github','context','require', input.script)(github,context,fakeRequire)
  .then(id => console.log(JSON.stringify({id})))
  .catch(error => console.log(JSON.stringify({error:error.message})))
"""


class ProveGatePubblicazione(unittest.TestCase):
    def setUp(self):
        if not shutil.which("node"):
            if os.environ.get("GITHUB_ACTIONS") == "true":
                self.fail("Node is required for the release gate regression")
            self.skipTest("Node unavailable")
        source = SCRIPT.read_text(encoding="utf-8")
        self.script = textwrap.dedent(source.split("          script: |\n", 1)[1]
                                      .split("\n  pubblica:\n", 1)[0])

    def invoke(self, **scenario):
        result = subprocess.run(
            ["node", "-e", HARNESS],
            input=json.dumps({"script": self.script, **scenario}),
            text=True, encoding="utf-8", capture_output=True, timeout=20, check=True,
        )
        return json.loads(result.stdout)

    def test_partial_push_and_full_manual(self):
        self.assertEqual(self.invoke(), {"id": 20})

    def test_full_push_remains_eligible(self):
        self.assertEqual(self.invoke(fullPush=True, noManual=True), {"id": 10})

    def test_missing_or_incomplete_ci_never_publishes(self):
        for scenario in (
            {"noManual": True},
            {"push": {"conclusion": "failure"}},
            {"otherPushFailed": True},
            {"manual": {"conclusion": "failure"}},
            {"manual": {"status": "in_progress"}},
            {"manual": {"head_sha": "b" * 40}},
            {"manual": {"head_branch": "other"}},
            {"manual": {"event": "pull_request"}},
            {"manual": {"path": ".github/workflows/apk.yml"}},
            {"manual": {"head_repository": {"id": 99}}},
            {"missingJob": "installer / Aggiornamento dalla 1.7.14"},
            {"missingJob": "android / apk"},
            {"badJob": "installer / Aggiornamento dalla 1.8.0-beta.21"},
            {"rc": True, "missingRC": True},
            {"missingArtifact": "MyCinema-Android"},
            {"expired": True}, {"duplicate": True}, {"empty": True},
            {"critical": True},
        ):
            with self.subTest(scenario=scenario):
                self.assertIn("error", self.invoke(**scenario))

    def test_latest_rc_required_and_accepted(self):
        self.assertEqual(self.invoke(rc=True), {"id": 20})


if __name__ == "__main__":
    unittest.main()
