// The private simulation binding owns the post-flush callback.
// Do not queue early credit or advance the client cursor before authorization.
export function creditGate(current){
  let winner=null,spent=false,closed=false
  return Object.freeze({
    allow(index){
      if(closed||spent||winner!==null||![0,1].includes(index)||current()!==true){
        closed=true
        return false
      }
      winner=['actor','partner'][index]
      return true
    },
    take(role){
      if(closed||spent||winner===null||role!==winner||current()!==true){
        closed=true
        throw Error('unconfirmed guild credit')
      }
      spent=true
    },
    close(){closed=true}
  })
}
