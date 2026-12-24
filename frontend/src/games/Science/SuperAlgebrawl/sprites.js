// 12x12 pixel-art sprites drawn from character grids (no image files needed).
// '.' is transparent; every other character is looked up in the sprite's palette.
export const SIZE = 12

export const SPRITES = {
  KING: {
    palette: { k: '#2b1a0e', b: '#a0622d', d: '#5b3a1a', w: '#fff8e1', y: '#ffd23f' },
    rows: [
      '...y.yy.y...',
      '...yyyyyy...',
      '..kkkkkkkk..',
      '.kbbbbbbbbk.',
      '.kbwkbbwkbk.',
      '.kbbbbbbbbk.',
      '.kbddddddbk.',
      '.kbdkddkdbk.',
      '..kddddddk..',
      '.wwkddddkww.',
      '..kkkkkkkk..',
      '............',
    ],
  },
  MOUSE: {
    palette: { k: '#2b2b3a', g: '#b8bcc8', p: '#ff9bb3', w: '#ffffff' },
    rows: [
      '.kk......kk.',
      'kppk....kppk',
      'kppkkkkkkppk',
      '.kkggggggkk.',
      '.kgggggggggk',
      '.kgwkgggkwgk',
      '.kggggppgggk',
      '..kgggggggk.',
      '...kkkkkkk..',
      '............',
      '............',
      '............',
    ],
  },
  HEDGEHOG: {
    palette: { k: '#2b1a0e', d: '#7a5230', s: '#f2c99a', w: '#ffffff', n: '#3a2414' },
    rows: [
      '..k.k.k.k...',
      '.kdkdkdkdkk.',
      'kddddddddddk',
      'kddddddddddk',
      'kdddddddsskk',
      'kddddddskwsk',
      'kddddddssssk',
      '.kddddddsnsk',
      '..kkkkkkkkk.',
      '............',
      '............',
      '............',
    ],
  },
  BLOB: {
    palette: { k: '#241033', v: '#8e44d6', w: '#ffffff', m: '#3b0f5c' },
    rows: [
      '............',
      '............',
      '....kkkk....',
      '..kkvvvvkk..',
      '.kvvvvvvvvk.',
      '.kvwkvvwkvk.',
      '.kvvvvvvvvk.',
      '.kvvmmmmvvk.',
      '.kvvvvvvvvk.',
      '..kkkkkkkk..',
      '............',
      '............',
    ],
  },
  BOSS: {
    palette: { k: '#1a0a24', v: '#5b1f8f', r: '#ff3b3b', w: '#ffffff' },
    rows: [
      'k..........k',
      'kk........kk',
      '.kk.kkkk.kk.',
      '..kkvvvvkk..',
      '.kvvvvvvvvk.',
      '.kvrkvvkrvk.',
      '.kvvvvvvvvk.',
      '.kvkwkwkwvk.',
      '.kvvvvvvvvk.',
      '..kkkkkkkk..',
      '............',
      '............',
    ],
  },
}

export const UNIT_NAME = { KING: 'Boar King', MOUSE: 'Mouse', HEDGEHOG: 'Hedgehog' }
