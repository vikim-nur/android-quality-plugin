# Build a private trial package from a web ballot. Only writes inside a new directory.
require "json"
require "yaml"
require "digest"
require "pathname"
require "shellwords"
require_relative "base"

abort "ruby profile.rb answers.json NEW_DIRECTORY --keep-base" unless ARGV.size == 3 && ARGV.last == "--keep-base"
survey = Pathname.new(__dir__)
root = survey.ascend.find { |p| (p / "nur-quality-plugin/build.gradle.kts").file? }
manifest = JSON.parse((survey / "manifest.json").read)
ballot = JSON.parse(File.read(ARGV[0]))
{"catalog" => "catalog.txt", "questionnaire" => "cards.json"}.each do |field, file|
  value = Digest::SHA256.file(survey / file).hexdigest
  abort "Другая редакция: #{file}" unless value == manifest[field] && value == ballot[field]
end
legacy_sha = manifest.fetch("baseCommit")
selection = ballot.fetch("base") { {"ref" => "v#{manifest.fetch('base')}", "sha" => legacy_sha, "version" => manifest.fetch('base')} }
abort "Некорректная база ответов" unless selection.is_a?(Hash) && selection["sha"].is_a?(String) && selection["sha"].match?(/\A[0-9a-f]{40}\z/)
base = SurveyBase.resolve(selection.fetch("sha"))
abort "Версия не соответствует коммиту" unless selection["version"] == base["version"]
rules = manifest.fetch("rules").to_h do |id, rule|
  [id, rule.merge("base" => base.fetch("overrides").fetch(id, rule["base"]))]
end
answers = ballot.fetch("answers")
abort "Некорректные ответы" unless answers.is_a?(Hash) && answers.all? { |id,v| rules.key?(id) && %w[on off later].include?(v) }
changes = answers.sort.select { |id,v| v != "later" && (v == "on") != rules[id]["base"] }
enabled = rules.transform_values { |rule| rule.fetch("base") }
changes.each { |id,vote| enabled[id] = vote == "on" }
{
  "standard:trailing-comma-on-call-site" => "standard:wrapping",
  "standard:trailing-comma-on-declaration-site" => "standard:wrapping",
  "standard:string-template-indent" => "standard:indent",
  "nur:class-layout" => "standard:argument-list-wrapping",
  "nur:compact-condition" => "nur:nested-lambda-wrapping",
  "nur:call-site-comma" => "nur:nested-lambda-wrapping",
  "nur:declaration-site-comma" => "nur:nested-lambda-wrapping"
}.each do |rule, dependency|
  abort "#{rule} требует #{dependency}" if enabled["ktlint:" + rule] && !enabled["ktlint:" + dependency]
end
{
  "standard:colon-spacing" => "nur:type-colon-spacing",
  "standard:class-signature" => "nur:class-layout",
  "standard:chain-method-continuation" => "nur:modifier-chain"
}.each do |standard, custom|
  abort "Пересекающиеся форматтеры: выберите #{standard} или #{custom}" if enabled["ktlint:" + standard] && enabled["ktlint:" + custom]
end
digest = Digest::SHA256.hexdigest([base["sha"], manifest["questionnaire"], changes].to_json)[0,16]
version = "#{base.fetch('version')}-profile.#{digest}"
branch = "profiles/#{version}"
out = Pathname.new(ARGV[1]).expand_path
abort "Нужен новый каталог вне репозитория" if out.exist? || out.to_s.start_with?(root.to_s + "/")
abort "Сначала сохраните изменения отслеживаемых файлов" unless system("git", "-C", root.to_s, "diff", "--quiet", "HEAD")
abort "Не удалось создать отдельную ветку #{branch}" unless system("git", "-C", root.to_s, "worktree", "add", "-b", branch, out.to_s, base.fetch("sha"))
# Use the profile-aware acceptance harness only on compatible upstream revisions.
acceptance = "ci/acceptance.py"
upstream = SurveyBase.git("show", "#{legacy_sha}:#{acceptance}")
current = (out / acceptance).read
tooling = (root / acceptance).read
abort "Несовместимая версия ci/acceptance.py" unless [upstream, tooling].include?(current)
(out / acceptance).write(tooling)
resources = out / "nur-quality-plugin/src/main/resources/quality"
editor = out / "config/profiles/nur-reference.editorconfig"
text = editor.read
yml = {}
changes.each do |id, vote|
  binding = rules.fetch(id)
  enabled = vote == "on"
  if binding["key"]
    key = binding["key"]
    line = "#{key} = #{enabled ? 'enabled' : 'disabled'}"
    pattern = /^#{Regexp.escape(key)}\s*=.*$/
    text = text.match?(pattern) ? text.sub(pattern, line) : text + "\n#{line}\n"
  else
    file = binding.fetch("file")
    config = yml[file] ||= YAML.safe_load((resources / file).read)
    group = config[binding.fetch("group")] ||= {"active" => true}
    settings = group[binding.fetch("name")] ||= {"severity" => "warning"}
    settings["active"] = enabled
  end
end
editor.write(text)
yml.each { |file,data| (resources / file).write(YAML.dump(data)) }
props = resources / "versions.properties"
props.write(props.read.sub(/^release=.*$/, "release=#{version}"))
puts "Версия: #{version}; изменений относительно #{base["version"]}: #{changes.size}"
gradle = ENV.fetch("GRADLE_BINARY", "gradle")
abort "Сборка не прошла" unless system(gradle, "-p", (out / "nur-quality-plugin").to_s, "publishAllPublicationsToDeliveryTestRepository")
files = manifest.fetch("files").keys + [acceptance]
abort "Не удалось сохранить профиль" unless system("git", "-C", out.to_s, "add", "--", *files) &&
  system("git", "-C", out.to_s, "commit", "-m", "Prepare #{version}")
sha = IO.popen(["git", "-C", out.to_s, "rev-parse", "HEAD"], &:read).strip
puts "Локальный Maven: #{out}/nur-quality-plugin/build/delivery-maven"
puts "id(\"kg.nur.quality\") version \"#{version}\""
puts "После проверки опубликуйте эту версию одной командой:"
puts Shellwords.join(["git", "-C", out.to_s, "push", "--atomic", "origin",
                      "#{sha}:refs/heads/#{branch}", "#{sha}:refs/tags/v#{version}"])
