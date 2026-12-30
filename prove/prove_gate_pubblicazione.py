"""Fail-closed release gate regression using the real embedded workflow JS."""
import json
import re
import hashlib
import struct
import sys
import tempfile
import zipfile
from unittest import mock
import os
import shutil
import subprocess
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from prove import verifica_apk
SCRIPT = ROOT / ".github/workflows/pubblica-beta.yml"
HARNESS = r"""
const fs = require('node:fs')
const input = JSON.parse(fs.readFileSync(0, 'utf8'))
const sha = 'a'.repeat(40)
const branch = 'hardening/stabilita-1.7.x'
const repository = {id: 42, full_name: 'owner/MyCinema'}
const full = ['piano', 'windows', 'funzioni', 'sicurezza', 'giro', 'web (impostazioni)',
  'web (pagine-player)', 'web (strumenti-tv-finestra)', 'web (390)',
  'web (412)', 'risultati', 'android / apk', 'iphone / ipa', 'installer / windows',
  'installer / Aggiornamento dalla 1.7.9',
  'installer / Aggiornamento dalla 1.7.14',
  'installer / Aggiornamento dalla 1.8.0-beta.21']
const partial = full.slice(0, full.indexOf('risultati') + 1)
const run = (id, event) => ({id, event, head_sha: sha, head_branch: branch,
  path: '.github/workflows/prove.yml', repository, head_repository: repository,
  status: 'completed', conclusion: 'success'})
const push = {...run(10, 'push'), ...input.push}
const manual = {...run(20, 'workflow_dispatch'), ...input.manual}
const jobs = (names) => names.map(name => ({name, status:'completed', conclusion:'success'}))
const packages = () => ['MyCinema-Installer', 'MyCinema-Android', 'MyCinema-iPhone'].map(name =>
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

    def test_the_notes_of_this_version_pass_the_release_check(self):
        """The release stops after the tag when the notes miss a part: beta.33 had no check for the TV."""
        versione = re.search(r'^VERSIONE = "(.+)"', (ROOT / "core/versione.py").read_text(encoding="utf-8"), re.M).group(1)
        note = (ROOT / "NOVITA.md").read_text(encoding="utf-8")
        self.assertEqual(note.splitlines()[0], "# Novità della versione " + versione)
        corrente = re.split(r"^## Novità della ", note, flags=re.M)[0]
        provare = re.split(r"^## ", re.split(r"^## COSA PROVARE$", corrente, flags=re.M)[1], flags=re.M)[0]
        for dispositivo in ("PC", "Telefono", "TV"):
            self.assertIn(f"**{dispositivo}**", provare)
        self.assertRegex(corrente, r"(?m)^## Problemi noti$")
        self.assertIn(f"'{versione}'", (ROOT / ".github/workflows/pubblica-beta.yml").read_text(encoding="utf-8"))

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
            {"missingJob": "iphone / ipa"},
            *({"missingJob": name} for name in ("funzioni", "sicurezza", "web (impostazioni)",
                                                "web (pagine-player)", "web (strumenti-tv-finestra)")),
            {"badJob": "installer / Aggiornamento dalla 1.8.0-beta.21"},
            {"rc": True, "missingRC": True},
            {"missingArtifact": "MyCinema-Android"},
            {"missingArtifact": "MyCinema-iPhone"},
            {"expired": True}, {"duplicate": True}, {"empty": True},
            {"critical": True},
        ):
            with self.subTest(scenario=scenario):
                self.assertIn("error", self.invoke(**scenario))

    def test_latest_rc_required_and_accepted(self):
        self.assertEqual(self.invoke(rc=True), {"id": 20})


class ProveFirmaAPK(unittest.TestCase):
    def setUp(self):
        self.temp = self.enterContext(tempfile.TemporaryDirectory())
        self.apk = Path(self.temp) / "candidate.apk"
        self.apk.write_bytes(b"synthetic test APK bytes")
        self.output = ("Verifies\nNumber of signers: 1\nSigner #1 certificate SHA-256 digest: "
                       + verifica_apk.FIRMA_BETA22 + "\n")

    def esegui(self, output=None, code=0, side_effect=None):
        with mock.patch.object(verifica_apk, "_apksigner", return_value=["java", "-jar", "apksigner.jar"]), \
             mock.patch.object(verifica_apk.subprocess, "run",
                               return_value=subprocess.CompletedProcess([], code, output or self.output, ""),
                               side_effect=side_effect) as run:
            digest = verifica_apk.verifica(self.apk)
            comando = run.call_args.args[0]
            self.assertEqual(comando[-6:], ["verify", "--verbose", "--print-certs",
                                           "--min-sdk-version", "26", str(self.apk.resolve())])
            return digest

    def test_pinned_signer_and_exact_digest(self):
        self.assertEqual(self.esegui(), hashlib.sha256(self.apk.read_bytes()).hexdigest())

    def test_tampered_apk_rejected_even_with_matching_output(self):
        with self.assertRaises(verifica_apk.FirmaNonValida):
            self.esegui(code=1)

    def test_wrong_missing_multiple_or_malformed_signer_rejected(self):
        for output in (self.output.replace(verifica_apk.FIRMA_BETA22, "a" * 64),
                       "Verifies\nNumber of signers: 1\n",
                       self.output.replace("Number of signers: 1", "Number of signers: 2"),
                       self.output + "Signer #2 certificate SHA-256 digest: " + verifica_apk.FIRMA_BETA22 + "\n",
                       self.output.replace("Signer #1", "Signer #2")):
            with self.subTest(output=output), self.assertRaises(verifica_apk.FirmaNonValida):
                self.esegui(output=output)

    def test_changed_during_verification_rejected(self):
        def mutate(*args, **kwargs):
            self.apk.write_bytes(b"changed")
            return subprocess.CompletedProcess([], 0, self.output, "")
        with self.assertRaises(verifica_apk.FirmaNonValida):
            self.esegui(side_effect=mutate)

    def test_missing_tool_and_timeout_fail_closed(self):
        with mock.patch.object(verifica_apk, "_apksigner", side_effect=verifica_apk.FirmaNonValida("missing")):
            with self.assertRaises(verifica_apk.FirmaNonValida):
                verifica_apk.verifica(self.apk)
        with self.assertRaises(subprocess.TimeoutExpired):
            self.esegui(side_effect=subprocess.TimeoutExpired("apksigner", 120))

    def test_publication_verifies_same_apk_before_release(self):
        publication = SCRIPT.read_text(encoding="utf-8").split("\n  pubblica:\n", 1)[1]
        verify = 'python prove/verifica_apk.py $apk'
        guard = 'if ($LASTEXITCODE -ne 0) { throw "Verifica obbligatoria apksigner fallita" }'
        self.assertIn('$apk = "pacchetti/CineFresh_Android_$v.apk"', publication)
        self.assertLess(publication.index(verify), publication.index(guard))
        self.assertLess(publication.index(guard), publication.index("gh release create"))
        self.assertIn("gh release create $env:GITHUB_REF_NAME $exe $apk", publication)

    def test_formato_apksigner_v2(self):
        output = self.output.replace("Signer #1 certificate", "V2 Signer: certificate")
        self.esegui(output=output)

    def test_formato_apksigner_v2_multiplo(self):
        output = self.output.replace("Signer #1 certificate", "V2 Signer: certificate")
        with self.assertRaises(verifica_apk.FirmaNonValida):
            self.esegui(output=output + output)

    def test_apk_reale(self):
        # Runs in the APK build job against its actual signed artifact. Test trust
        # is deliberately separate from the immutable trusted release fingerprint.
        path = os.environ.get("MYCINEMA_TEST_APK")
        if not path:
            self.skipTest("Real signed APK supplied only by the APK build job")
        apk = Path(path)
        cert, digest = verifica_apk.leggi_firma(apk)
        self.assertEqual(verifica_apk.verifica(apk, attesa=cert), digest)
        altro = ("0" if cert[0] != "0" else "1") + cert[1:]
        with self.assertRaises(verifica_apk.FirmaNonValida):
            verifica_apk.verifica(apk, attesa=altro)
        # Flip compressed entry data in a copy; do not modify the uploaded APK.
        alterato = Path(self.temp) / "alterato.apk"
        shutil.copyfile(apk, alterato)
        with zipfile.ZipFile(alterato) as archive:
            entry = next(i for i in archive.infolist() if not i.is_dir() and i.compress_size > 0)
        with alterato.open("r+b") as f:
            f.seek(entry.header_offset)
            header = f.read(30)
            nome, extra = struct.unpack_from("<HH", header, 26)
            f.seek(entry.header_offset + 30 + nome + extra)
            byte = f.read(1)
            self.assertEqual(len(byte), 1)
            f.seek(-1, 1)
            f.write(bytes([byte[0] ^ 1]))
        with self.assertRaisesRegex(verifica_apk.FirmaNonValida, "verifica crittografica fallita"):
            verifica_apk.verifica(alterato, attesa=cert)
        self.assertEqual(verifica_apk._sha256(apk), digest)


if __name__ == "__main__":
    unittest.main()
