# Called after a stable package has been downloaded and verified by release CI.
require_relative '../docs/survey/pilot5/base'
require 'rubygems/version'

version = ARGV.fetch(0)
exit 0 if version.include?('-rc.') || version.include?('-profile.')
abort 'Expected stable or pilot version' unless version.match?(/\A\d+\.\d+\.\d+(?:-pilot\.\d+)?\z/)
ref = "v#{version}"
sha = SurveyBase.git('rev-parse', '--verify', "refs/tags/#{ref}^{commit}").strip
path = SurveyBase::DIR / 'versions.json'
index = JSON.parse(path.read)
abort 'Catalog mismatch' unless index['catalog'] == SurveyBase::MANIFEST.fetch('catalog')
existing = (index['versions'] + index['review']).find { |item| item['version'] == version }
abort 'Published tag moved' if existing && existing['sha'] != sha
begin
  base = SurveyBase.resolve(ref)
  raise 'Версия пакета не совпадает с тегом' unless base['version'] == version
  bucket = 'versions'
rescue RuntimeError => e
  bucket = 'review'
  base = {'sha' => sha, 'ref' => ref, 'version' => version, 'reason' => e.message}
  warn "#{version}: #{e.message}"
end
%w[versions review].each { |key| index[key].reject! { |item| item['version'] == version } }
index[bucket] << base
# Stable releases are preferred to historical pilots even after renumbering.
index[bucket].sort_by! { |item| [item['version'].include?('-pilot.') ? 0 : 1, Gem::Version.new(item['version'])] }.reverse!
path.write(JSON.pretty_generate(index) + "\n")
