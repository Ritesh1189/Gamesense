// Single source of truth for the three streams and the four games shown to students.
// Facts here (level counts, skills practised) mirror what the backend actually provides.
import { ArtsArt, CommerceArt, NewsThumb, PixelThumb, ScienceArt, ShopThumb, TubeThumb } from '../../components/illustrations'

export const STREAMS = [
  {
    key: 'science', title: 'Science', tagline: 'Experiments, puzzles and number battles.',
    Art: ScienceArt, tone: { solid: '#1d4ed8', soft: 'from-sky-100 to-blue-200', ring: 'ring-blue-300', text: 'text-blue-800', bar: '#2563eb' },
    skills: ['Logical reasoning', 'Problem-solving', 'Planning'],
    games: [
      { key: 'TEST_TUBE_COLOR_SORTER', name: 'Test Tube Color Sorter', play: '/student/play/test-tube-color-sorter', Thumb: TubeThumb, vibe: 'Cartoon lab',
        blurb: 'Pour and sort glowing liquids until every tube holds one colour. Plan your moves before you pour!',
        facts: ['10 levels', 'Easy to hard'], skills: ['Planning', 'Problem-solving', 'Memory'] },
      { key: 'SUPER_ALGEBRAWL', name: 'Super Algebrawl', play: '/student/play/super-algebrawl', Thumb: PixelThumb, vibe: 'Retro pixel RPG',
        blurb: 'Lead the Boar King and his squad. Combine numbers with maths cards to hit each enemy\'s target exactly.',
        facts: ['9 levels', 'Boss battles'], skills: ['Maths reasoning', 'Logical thinking', 'Adapting'] },
    ],
  },
  {
    key: 'commerce', title: 'Commerce', tagline: 'Run a shop, read the market, grow your profit.',
    Art: CommerceArt, tone: { solid: '#b45309', soft: 'from-amber-100 to-orange-200', ring: 'ring-amber-300', text: 'text-amber-900', bar: '#d97706' },
    skills: ['Money planning', 'Decision-making', 'Risk'],
    games: [
      { key: 'BAZAAR_BOSS', name: 'Bazaar Boss: Run Your Shop', play: '/student/play/bazaar-boss', Thumb: ShopThumb, vibe: 'Cartoon shop',
        blurb: 'Buy stock, set prices, handle festivals and rain, and finish day 10 with the best profit without running out of cash.',
        facts: ['3 shops', '10 days each'], skills: ['Financial planning', 'Budgeting', 'Risk'] },
    ],
  },
  {
    key: 'arts', title: 'Arts', tagline: 'Report the news fairly and make tough calls.',
    Art: ArtsArt, tone: { solid: '#6d28d9', soft: 'from-violet-100 to-purple-200', ring: 'ring-violet-300', text: 'text-violet-900', bar: '#7c3aed' },
    skills: ['Communication', 'Critical thinking', 'Ethics'],
    games: [
      { key: 'NEWSROOM_RUSH', name: 'Newsroom Rush: Editor for a Day', play: '/student/play/newsroom-rush', Thumb: NewsThumb, vibe: 'Newspaper desk',
        blurb: 'Check sources, spot fake news, pick a fair headline and publish before the deadline. Then face an ethical choice.',
        facts: ['5 rounds', 'Beat the clock'], skills: ['Communication', 'Critical thinking', 'Ethics'] },
    ],
  },
]

export const streamByKey = Object.fromEntries(STREAMS.map((s) => [s.key, s]))
