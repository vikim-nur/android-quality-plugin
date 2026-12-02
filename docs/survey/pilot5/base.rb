require 'digest'
require 'json'
require 'open3'
require 'yaml'
require 'pathname'

# Resolve once, then use immutable Git objects for validation and packaging.
module SurveyBase
  DIR = Pathname.new(__dir__)
  ROOT = DIR.ascend.find { |p| (p / 'nur-quality-plugin/build.gradle.kts').file? }
  MANIFEST = JSON.parse((DIR / 'manifest.json').read)
  PROPERTIES = 'nur-quality-plugin/src/main/resources/quality/versions.properties'

  def self.git(*args)
    text, status = Open3.capture2('git', '-C', ROOT.to_s, *args)
    abort 'База недоступна. Проверьте ссылку и выполните git fetch origin --tags.' unless status.success?
    text
  end

  def self.resolve(ref)
    abort 'Нужен доверенный тег или ветка (например origin/main).' unless ref.is_a?(String) && ref.match?(/\A[\w][\w.\/-]*\z/)
    sha = git('rev-parse', '--verify', "#{ref}^{commit}").strip
    legacy = MANIFEST.fetch('baseCommit')
    changed = git('diff', '--name-only', legacy, sha, '--', 'nur-ktlint-rules', 'nur-detekt-rules').lines.map(&:strip)
    rules = MANIFEST.fetch('rules')
    overrides = {}
    MANIFEST.fetch('files').each do |path, digest|
      next if path == PROPERTIES
      text = git('show', "#{sha}:#{path}")
      next if Digest::SHA256.hexdigest(text) == digest
      # Only extract switches that have a reviewed card. Compare the rest of the
      # config semantically, so new rules do not silently inherit an old card.
      original = git('show', "#{legacy}:#{path}")
      if path.end_with?('.editorconfig')
        keys = rules.each_with_object({}) { |(id, rule), map| map[rule['key']] = id if rule['key'] }
        strip = lambda do |content, current|
          seen = {}
          other = content.lines.map do |line|
            match = line.strip.match(/\A([\w-]+)\s*=\s*(enabled|disabled)\z/)
            id = match && keys[match[1]]
            next line.rstrip unless id
            raise "Несколько областей действия для #{id}" if seen.key?(id)
            seen[id] = match[2] == 'enabled'
            overrides[id] = seen[id] if current && seen[id] != rules[id]['base']
            nil
          end
          [other.compact.reject(&:empty?), seen]
        end
        old_rest, old_keys = strip.call(original, false)
        new_rest, new_keys = strip.call(text, true)
        changed.concat(old_keys.keys - new_keys.keys)
        changed.concat((new_rest - old_rest) + (old_rest - new_rest)) unless old_rest == new_rest
        changed << path if old_rest != new_rest && changed.empty?
      else
        old_doc = YAML.safe_load(original)
        new_doc = YAML.safe_load(text)
        bindings = rules.select { |_, rule| rule['file'] == File.basename(path) }
        groups = bindings.values.map { |binding| binding['group'] }.uniq
        groups.each do |group|
          before = old_doc[group] || {}; after = new_doc[group] || {}
          known = bindings.values.select { |rule| rule['group'] == group }.map { |rule| rule['name'] }
          changed.concat(((after.keys - before.keys) - known - ['active']).map { |name| "#{group}.#{name}" })
          changed << group if before['active'] != after['active'] && !(before.empty? && after['active'] == true)
        end
        changed.concat(new_doc.keys - old_doc.keys - groups)
        bindings.each do |id, rule|
          group, name = rule.values_at('group','name')
          before = old_doc.dig(group, name, 'active'); after = new_doc.dig(group, name, 'active')
          next if before == after
          if [true, false].include?(after)
            overrides[id] = after if after != rule['base']
          else
            changed << id  # Implicit engine defaults must be reviewed.
          end
        end
      end
    end
    props = git('show', "#{sha}:#{PROPERTIES}")
    changed << PROPERTIES unless props.lines.reject { |line| line.start_with?('release=') } == git('show', "#{legacy}:#{PROPERTIES}").lines.reject { |line| line.start_with?('release=') }
    raise "Нужна новая редакция анкеты: изменились правила/настройки: #{changed.join(', ')}" unless changed.empty?
    version = props[/^release=([0-9][\w.-]*)$/, 1]
    abort 'Некорректная версия базы' unless version
    {'ref' => ref, 'sha' => sha, 'version' => version, 'overrides' => overrides}
  end
end

if $PROGRAM_NAME == __FILE__
  abort 'ruby base.rb TAG_OR_BRANCH NEW.html' unless ARGV.size == 2
  base = SurveyBase.resolve(ARGV[0]); target = ARGV[1]
  page = (SurveyBase::DIR.parent / 'index.html').read.sub(/^const initialBase = .*;$/) { "const initialBase = #{JSON.generate(base)};" }
  File.open(target, 'wx') { |file| file.write(page) }
  puts "#{target}: #{base['ref']} @ #{base['sha']}"
end
