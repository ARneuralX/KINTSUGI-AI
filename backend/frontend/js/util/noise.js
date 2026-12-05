/** Small deterministic value noise for organic membrane motion. */
export function noise(x,y,t=0){const n=Math.sin(x*127.1+y*311.7+t*17.13)*43758.5453;return (n-Math.floor(n))*2-1;}
