import React from 'react'
import Hero from '../components/Hero'
import PlatformModules from '../components/PlatformModules'
import { Sticker } from 'lucide-react'
import StickyCards from '../components/StickyCards'
import CardAnimation from '../components/Cardflex'
import Stats from '../components/Stats'
import FAQ from '../components/FAQ'

const LandingPage = () => {
  return (
    <div>
        <Hero/>
       
        <PlatformModules/>
        <StickyCards/>
        <FAQ/>
    </div>
  )
}

export default LandingPage