require 'digest'
require 'json'
require 'open3'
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
    MANIFEST.fetch('files').each do |path, digest|
      next if path == PROPERTIES
      changed << path unless Digest::SHA256.hexdigest(git('show', "#{sha}:#{path}")) == digest
    end
    props = git('show', "#{sha}:#{PROPERTIES}")
    changed << PROPERTIES unless props.lines.reject { |line| line.start_with?('release=') } == git('show', "#{legacy}:#{PROPERTIES}").lines.reject { |line| line.start_with?('release=') }
    abort "Нужна новая редакция анкеты: изменились правила/настройки: #{changed.join(', ')}" unless changed.empty?
    version = props[/^release=([0-9][\w.-]*)$/, 1]
    abort 'Некорректная версия базы' unless version
    {'ref' => ref, 'sha' => sha, 'version' => version}
  end
end

if $PROGRAM_NAME == __FILE__
  abort 'ruby base.rb TAG_OR_BRANCH NEW.html' unless ARGV.size == 2
  base = SurveyBase.resolve(ARGV[0]); target = ARGV[1]
  page = (SurveyBase::DIR / 'index.html').read.sub(/^const initialBase = .*;$/) { "const initialBase = #{JSON.generate(base)};" }
  File.open(target, 'wx') { |file| file.write(page) }
  puts "#{target}: #{base['ref']} @ #{base['sha']}"
end
