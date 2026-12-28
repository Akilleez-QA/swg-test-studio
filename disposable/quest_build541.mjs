// The signed Python assignment pins the service identity and actual generation.
// Never allow a new binary with the previous QA class, or vice versa.
export function questBuild541(task) {
  return task?.setup==='3a89e0ffdc99c52b545698163b4df440231eb717cccfdf248f4d777feb16385f' && (
    (task.build==='c63825ac443c7e01fd7474df9d0d4e0079074aad817aeabcf4c37f418649be21' &&
     task.player_utility==='739c117779dc26a905e06792343a6680381aa71b7e3e87397634859d35176620') ||
    (task.build==='4b785474b73291f98bab68e6987b63dd3abb91c006884e4ed31e8062b12f7755' &&
     task.player_utility==='b17929a6dbddf9b6bc86db823244d8d280aa76844a549945e1c62afa726e0454'))
}
