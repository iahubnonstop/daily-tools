const assert=require('node:assert/strict')
const script=require('node:fs').readFileSync(__dirname+'/index.html','utf8').split('<script>')[1].split('</script>')[0]
new Function(script)
const {parse,markdown}=new Function(script.split('const $=')[0]+';return {parse,markdown}')()
assert.deepEqual(parse(' # Title\r\n- [x] Demo\n1. demo\n• [ ] Repo\n'),[{label:'Demo',done:true},{label:'Repo',done:false}])
assert.equal(parse('  \n').length,0)
assert.equal(markdown(parse('* [X] Demo')), '# Submission checklist\n\n- [x] Demo\n')
assert.ok(!markdown(parse('<img>')).includes('<img>'))
console.log('Passed parsing, deduplication, completion and export tests')
