import React from 'react'
import Hero from '../components/Hero'
import PlatformModules from '../components/PlatformModules'
import { Sticker } from 'lucide-react'
import StickyCards from '../components/StickyCards'

const LandingPage = () => {
  return (
    <div>
        <Hero/>
        <PlatformModules/>
        <StickyCards/>
    </div>
  )
}

export default LandingPage