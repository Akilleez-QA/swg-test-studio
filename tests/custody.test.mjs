import test from 'node:test';
import assert from 'node:assert/strict';
import { custody, handState, equipBaseline, equipWitness, restored } from '../swg_test_studio/custody.mjs';

const actor = 'object/creature/player/shared_human_female.iff';
const bag = 'object/tangible/inventory/shared_character_inventory.iff';
const bouquet = 'object/tangible/holiday/love_day/rewards_11/shared_love_day_prop_2011_flowers.iff';
const prop = 'object/tangible/test/shared_prop.iff';

// Synthetic EntityIndex view and descriptor rows. All identities are synthetic.
function fixture() {
  const rows = new Map();
  let life = 0;
  function create(id, template, parent, arrangement) {
    const obj = {id, template, parent, arrangement, life: ++life, present: true, ready: true};
    rows.set(id, obj);
    return obj;
  }
  const self = create('1', actor, '0');
  const inventory = create('2', bag, '1', 0);
  const target = create('3', bouquet, '2', -1);
  const index = {
    get: id => rows.get(id),
    values: () => rows.values(),
    *children(id) { for (const o of rows.values()) if (o.parent === id) yield o; },
  };
  const binding = {actor:'1', inventory:'2', item:'3', template:bouquet, arrangement:4,
    generation:7, actorLife:1, inventoryLife:2, itemLife:3};
  const slots = new Map([[bag, [['inventory']]], [bouquet, [,,,,['hold_r']]],
    [prop, [['hold_r'], ['hold_l'], ['back', 'hold_r'], ['back'], ['chest1']]]]);
  const current = {generation:7, revision:10, complete:true, slots, hold_r:null};
  const args = [index, binding, current];
  function wear() {
    target.parent = '1';
    target.arrangement = 4;
    current.hold_r = '3';
    current.revision++;
  }
  function putBack() {
    target.parent = '2';
    target.arrangement = -1;
    current.hold_r = null;
    current.revision++;
  }
  return {args, self, inventory, target, create, rows, index, binding, current, slots, wear, putBack};
}

test('baseline → actual equipped witness → same direct inventory with hand clear', () => {
  const f = fixture();
  f.create('4', prop, '1', 4); // same numeric index, different actual slots
  f.create('5', prop, '2', -1);
  assert.equal(custody(...f.args), 'held');
  assert.equal(handState(...f.args), 'empty');
  const base = equipBaseline(...f.args);
  assert.ok(base);
  assert.equal(JSON.stringify(base), '{}');
  assert.equal(restored(...f.args, base), false);
  f.wear();
  assert.equal(custody(...f.args), 'equipped');
  assert.equal(handState(...f.args), 'target');
  assert.equal(equipBaseline(...f.args), null);
  const witness = equipWitness(...f.args, base);
  assert.ok(witness);
  assert.equal(restored(...f.args, witness), false);
  f.putBack();
  assert.equal(restored(...f.args, witness), true);
});

test('a different arrangement or a multi-slot object can occupy hold_r', () => {
  for (const arrangement of [0, 2]) {
    const f = fixture();
    f.create('4', prop, '1', arrangement);
    f.current.hold_r = '4';
    assert.equal(handState(...f.args), 'occupied');
    assert.equal(equipBaseline(...f.args), null);
    f.wear();
    assert.equal(custody(...f.args), 'unknown');
    assert.equal(handState(...f.args), 'unknown');
  }
});

test('missing, conflicting or inferred authority never grants an empty slot', () => {
  for (const invalidate of [
    f => { delete f.current.hold_r; }, f => { f.current.hold_r = '0'; },
    f => { f.current.hold_r = '4'; }, f => { f.current.hold_r = 0; },
    f => { f.create('4', prop, '1', 0); },
    f => { f.create('4', prop, '1', undefined); },
    f => { f.create('4', prop, '1', 1).ready = false; },
    f => { f.create('4', prop, '1', 1); f.slots.delete(prop); },
    f => { f.create('4', prop, '1', 1); f.slots.get(prop)[1] = ['hold_l','hold_l']; },
    f => { f.slots.delete(bag); }, f => { f.slots.delete(bouquet); },
    f => { f.slots.get(bouquet)[4] = ['hold_l']; },
    f => { f.slots.get(bouquet)[4] = ['hold_r','other']; },
    f => { f.slots.get(bag)[0] = ['back']; },
  ]) {
    const f = fixture();
    invalidate(f);
    assert.equal(handState(...f.args), 'unknown');
    assert.equal(equipBaseline(...f.args), null);
  }
});

test('inventory-only mode needs a matching direct item and cannot approve equipment', () => {
  const f = fixture();
  f.target.template = f.binding.template = prop;
  f.binding.arrangement = -1;
  delete f.current.slots;
  delete f.current.hold_r;
  assert.equal(custody(...f.args), 'held');
  assert.equal(equipBaseline(...f.args), null);
  f.wear();
  assert.equal(custody(...f.args), 'unknown');
  f.binding.arrangement = 4;
  assert.equal(custody(...f.args), 'unknown');
});

test('nested and foreign containment require a complete positive alternative path', () => {
  const f = fixture();
  f.create('4', prop, '2', -1);
  f.target.parent = '4';
  assert.equal(custody(...f.args), 'elsewhere');
  assert.equal(equipBaseline(...f.args), null);
  f.create('5', actor, '0');
  f.create('6', bag, '5', 0);
  f.target.parent = '6';
  assert.equal(custody(...f.args), 'elsewhere');
  f.rows.delete('5');
  assert.equal(custody(...f.args), 'unknown');
  f.target.parent = '4';
  f.rows.get('4').parent = '3';
  assert.equal(custody(...f.args), 'unknown');
  for (const parent of ['0','3',null,undefined,'999']) {
    f.target.parent = parent;
    assert.equal(custody(...f.args), 'unknown');
  }
});

test('an unattested or wrong direct attachment never proves equip', () => {
  const f = fixture();
  const base = equipBaseline(...f.args);
  f.wear();
  f.current.hold_r = null;
  assert.equal(custody(...f.args), 'unknown');
  assert.equal(equipWitness(...f.args, base), null);
  f.target.arrangement = 0;
  f.slots.get(bouquet)[0] = ['hold_l'];
  assert.equal(custody(...f.args), 'elsewhere');
  assert.equal(equipWitness(...f.args, base), null);
  f.target.arrangement = undefined;
  assert.equal(custody(...f.args), 'unknown');
});

test('reject missing or reused identities, generations, contradictory child views and bad bindings', () => {
  for (const invalidate of [
    f => { f.current.generation++; }, f => { f.current.complete = false; },
    f => { f.current.revision = 0; }, f => { f.self.ready = false; },
    f => { f.inventory.parent = '0'; }, f => { f.inventory.life++; },
    f => { f.target.life++; }, f => { f.self.life = 22; },
    f => { f.target.template = prop; }, f => { f.target.template = 1234; },
    f => { f.target.present = false; }, f => { f.target.arrangement = undefined; },
    f => { f.inventory.template = prop; }, f => { f.binding.actor = '2'; },
    f => { f.create('8', bag, '1', 0); }, f => { f.self.parent = '3'; },
    f => { f.index.children = () => []; }, f => { f.index.values = () => []; },
    f => { f.rows.delete('2'); }, f => { f.binding.itemLife = '3'; },
  ]) {
    const f = fixture();
    invalidate(f);
    assert.equal(custody(...f.args), 'unknown');
    assert.equal(equipBaseline(...f.args), null);
  }
  for (const bad of ['-1','0','03','+3','3.0','3\n','9223372036854775808',3n,3,null]) {
    const f = fixture();
    f.rows.delete('3');
    f.target.id = f.binding.item = bad;
    f.rows.set(bad, f.target);
    assert.equal(custody(...f.args), 'unknown');
  }
});

test('receipts bind connection, generation, item and strictly advancing revision', () => {
  const f = fixture();
  const base = equipBaseline(...f.args);
  const g = fixture();
  g.wear();
  assert.equal(equipWitness(...g.args, base), null);
  f.wear();
  assert.equal(equipWitness(...f.args, {}), null);
  f.current.revision--;
  assert.equal(equipWitness(...f.args, base), null);
  f.current.revision++;
  const witness = equipWitness(...f.args, base);
  f.putBack();
  f.current.revision--;
  assert.equal(restored(...f.args, witness), false);
  f.current.revision++;
  f.current.generation = f.binding.generation = 8;
  assert.equal(restored(...f.args, witness), false);
  f.current.generation = f.binding.generation = 7;
  f.target.life = f.binding.itemLife = 20;
  assert.equal(restored(...f.args, witness), false);
});

test('no unchanged, forged, displaced or incomplete restoration', () => {
  for (const mutate of [
    f => { f.rows.get('4').parent = '2'; f.rows.get('4').arrangement = -1; },
    f => { f.rows.delete('4'); }, f => { f.rows.delete('5'); },
    f => { f.current.hold_r = '3'; }, f => { f.target.parent = '5'; },
    f => { f.create('6', prop, '2', -1); },
    f => { f.inventory.life = f.binding.inventoryLife = 50; },
    f => { f.self.life = f.binding.actorLife = 51; },
  ]) {
    const f = fixture();
    f.create('4', prop, '1', 1);
    f.create('5', prop, '2', -1);
    const base = equipBaseline(...f.args);
    assert.equal(restored(...f.args, {}), false);
    assert.equal(equipWitness(...f.args, base), null);
    f.wear();
    const witness = equipWitness(...f.args, base);
    assert.ok(witness);
    f.putBack();
    mutate(f);
    assert.equal(restored(...f.args, witness), false);
  }
});

test('one valid advancement consumes the corresponding private receipt', () => {
  const f = fixture();
  const base = equipBaseline(...f.args);
  f.wear();
  const witness = equipWitness(...f.args, base);
  assert.ok(witness);
  f.current.revision++;
  assert.equal(equipWitness(...f.args, base), null);
  f.putBack();
  assert.equal(restored(...f.args, witness), true);
  f.current.revision++;
  assert.equal(restored(...f.args, witness), false);
});

test('a changed or dropped reported quantity prevents asserting restoration', () => {
  for (const key of ['3', '4']) {
    const f = fixture();
    f.create('4', prop, '2', -1);
    const row = f.rows.get(key);
    row.count = 2;
    const base = equipBaseline(...f.args);
    f.wear();
    const witness = equipWitness(...f.args, base);
    assert.ok(witness);
    f.putBack();
    row.count = 1;
    assert.equal(restored(...f.args, witness), false);
    delete row.count;
    assert.equal(restored(...f.args, witness), false);
  }
});

test('gift recipient with no bound item cannot be treated as an owner', () => {
  const f = fixture();
  f.binding.item = null;
  assert.equal(custody(...f.args), 'unknown');
  assert.equal(equipBaseline(...f.args), null);
});
