from pathlib import Path
import subprocess
import re
def clean(s):
    return re.sub(r'^#(?:pragma once|include ".*")','',s,flags=re.M)
header=Path('Applied1324.h').read_text()
api="""
#include <thread>
#include <atomic>
#include <string>
namespace qa1315 {
struct Simulation1319;
struct Binding1319 {
 explicit Binding1319(Simulation1319 const &);
 bool attach() noexcept;
 void close() noexcept;
 template<class F> bool afterUpdate(F &&f) noexcept { return false; }
 template<class T> bool project(std::string const&,std::string const&,T&) noexcept;
};
}
"""
api+=clean(header)+"""
struct Sink;
void check(qa1315::Applied1324 &a,Sink &s,bool (*allow)(int)){
 a.onApplied(allow);a.attachVerified();a.afterUpdate();a.project("actor","credit",s);a.close();
}
"""
assert header.count('enable(index)')==1
assert header.index('fired=true')<header.index('enable(index)')
assert 'registered || !allow' in header and 'kind=="credit" && !fired' in header
assert 'thread!=std::this_thread::get_id() || running' in header
assert not re.search('[a-f0-9]{24,}|/private/|/Users/',header)
subprocess.run(['clang++','-std=c++14','-fsyntax-only','-x','c++','-'],input=api,text=True,check=True)
