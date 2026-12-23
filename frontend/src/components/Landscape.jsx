// Local vector artwork. The forest and water use deterministic marks, never network images.
import { useId } from 'react'

const wave = (n) => (Math.sin(n * 91.77) + 1) / 2
function Grove({ start, end, y, height, color, density, slope = 0 }) {
  return (
    <g fill={color}>
      {Array.from({ length: density }, (_, i) => {
        const t = i / density,
          x = start + (end - start) * t
        const base = y + slope * t
        const h = height * (0.18 + wave(i + start) * 0.76)
        return (
          <path
            key={i}
            transform={`translate(${x} ${base}) scale(${h / 100})`}
            d="M0 -100L-6 -75 -3 -77 -12 -57 -6 -60 -16 -38 -8 -41 -22 -16 -3 -19 -2 0 2 0 3 -19 22 -14 10 -42 17 -38 6 -60 12 -57 3 -76 6 -75Z"
          />
        )
      })}
    </g>
  )
}

export default function Landscape({ className = '' }) {
  const id = useId().replaceAll(':', '')
  const paint = (name) => `url(#${id}${name})`
  return (
    <svg
      className={`landscape ${className}`}
      aria-hidden="true"
      viewBox="0 0 880 600"
      preserveAspectRatio="xMidYMid slice"
    >
      <defs>
        <linearGradient id={id + 'sky'} x2="0" y2="1">
          <stop stopColor="var(--sky)" />
          <stop offset=".57" stopColor="var(--haze)" />
        </linearGradient>
        <linearGradient id={id + 'water'} x2=".3" y2="1">
          <stop stopColor="var(--glow)" />
          <stop offset="1" stopColor="var(--lake)" />
        </linearGradient>
        <linearGradient id={id + 'fade'}>
          <stop stopColor="var(--wash)" />
          <stop offset="1" stopColor="var(--wash)" stopOpacity="0" />
        </linearGradient>
        <linearGradient id={id + 'hill'} x2=".2" y2="1">
          <stop stopColor="var(--far)" />
          <stop offset="1" stopColor="var(--glow)" />
        </linearGradient>
      </defs>
      <path fill={paint('sky')} d="M0 0H880V600H0Z" />
      <circle cx="538" cy="181" r="118" fill="var(--sun)" opacity=".12" />
      <circle cx="538" cy="181" r="78" fill="var(--sun)" />
      <g fill="var(--cloud)" opacity=".68">
        <path d="M82 161q50-5 103-10 88-37 153 2l88 8zM536 185q59-7 88-7 30-29 89-5l104 10zM613 81l46-6q20-21 59-4l61 9z" />
      </g>
      <path
        fill={paint('hill')}
        d="M0 305L102 256 125 265 192 215 243 238 301 200 326 205 381 163 412 193 435 198 485 224 506 220 568 244 667 189 693 203 753 144 804 184 880 155V392H0Z"
      />
      <path
        fill="var(--cloud)"
        opacity=".45"
        d="M301 200l25 5 55-42-19 34 30-15 43 16-53-35-54 38zM680 203l73-59-14 32 22-9 43 17-51-40z"
      />
      <path
        fill="var(--far)"
        d="M0 210L70 167 170 208Q222 199 299 252L355 265Q395 292 466 303L624 336H0Z"
      />
      <path
        fill="var(--middle)"
        opacity=".65"
        d="M880 185Q759 210 691 243T539 290Q488 313 429 326H880Z"
      />
      <path fill="var(--middle)" d="M0 232Q128 209 260 280T530 333H0Z" />
      <path fill={paint('water')} d="M0 330H880V600H0Z" />
      <path
        fill="var(--middle)"
        opacity=".36"
        d="M0 330h457l-140 32 18 7-177 34L0 394zM880 330H496l114 23-23 6 151 21 142 35z"
      />
      <g fill="var(--sun)">
        {Array.from({ length: 47 }, (_, i) => (
          <rect
            key={i}
            y={333 + i * 4.6}
            x={472 + wave(i) * 78}
            rx="3"
            width={9 + wave(i + 13) * 89}
            height={1 + wave(i) * 2.5}
            opacity={0.78 - i / 74}
          />
        ))}
      </g>
      <g stroke="var(--cloud)" strokeLinecap="round" opacity=".55">
        {Array.from({ length: 56 }, (_, i) => (
          <path
            key={i}
            d={`M${wave(i * 2) * 890} ${343 + wave(i * 2 + 1) * 200}h${10 + wave(i) * 84}`}
          />
        ))}
      </g>
      <Grove start={630} end={890} y={344} height={74} density={65} slope={-105} color="var(--trees)" />
      <path fill="var(--trees)" d="M880 224Q798 233 735 282Q688 299 636 325L535 340Q786 352 880 358Z" />
      <Grove start={116} end={380} y={282} height={60} density={55} slope={73} color="var(--trees)" />
      <path fill="var(--trees)" d="M0 244Q122 228 222 292L412 355 0 389Z" />
      <path
        fill="none"
        stroke="var(--inkland)"
        strokeWidth="2.7"
        strokeLinecap="round"
        d="M363 102q10-1 15 6 2-10 13-14M420 128q6 0 10 5 2-8 9-10M398 71q5 0 8 4 2-7 8-9"
      />
      <Grove start={733} end={940} y={445} height={190} density={31} slope={-139} color="var(--near)" />
      <path fill="var(--near)" d="M880 243Q826 317 724 405T520 498L880 515Z" />
      <Grove
        start={784}
        end={912}
        y={591}
        height={384}
        density={12}
        slope={-190}
        color="var(--inkland)"
      />
      <path
        fill="var(--inkland)"
        d="M880 347Q814 398 722 441L686 442 603 470 504 465 422 477 399 492 453 517 395 530 356 555 194 579 101 600H880Z"
      />
      <path fill="var(--near)" d="M403 491l19-14 81-12 98 5 85-28-78 45-76 9zM455 518l122 22-232 25z" />
      <g transform="translate(553 469)">
        <path d="M-11-86q-17 7-14 42L-9-3h50L21-79Z" fill="var(--inkland)" />
        <path
          d="M-10 -90l-4 12-20 9-12 49 22-6 12-19-5 36L18-5l-6-40 17 20 19 5-24-48-19-9-1-13Z"
          fill="#cd784e"
        />
        <path d="M-18-70l-14 6-14 44 7-2zM7-70l14 4 27 46-6 2Z" fill="#f4b37d" />
        <path d="M-18-88q-11-25 9-32 3-15 15-10 11 4 5 14 15 13 3 27L7-78-9-80Z" fill="#172f2e" />
        <path d="M-15-86q15 8 27-1l5 13-12 20-24-16z" fill="#a54f34" />
        <path d="M-26-25q-35-13-40-3-6 18 41 27L9 2q45-9 49-22 1-13-12-11l-29 11Z" fill="#142f32" />
        <path d="M-40-22l51 13 35-15-16 15L8-6z" fill="#3e635d" />
      </g>
      <Grove start={92} end={300} y={611} height={155} density={25} slope={-30} color="var(--near)" />
      <rect className="veil" width="40%" height="100%" fill={paint('fade')} />
    </svg>
  )
}
