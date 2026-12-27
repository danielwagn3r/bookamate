// Commit messages: README.md, "Commit convention". Run by the commitlint hooks in
// .pre-commit-config.yaml, which bring commitlint and this preset.
export default {
  extends: ["@commitlint/config-conventional"],
  rules: {
    "subject-case": [2, "always", "sentence-case"],
  },
};
