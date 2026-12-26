// SPDX-License-Identifier: GPL-3.0-or-later
#include <m3shapes/shapes/materialshapes.hpp>
#include <m3shapes/morph/morph.hpp>
#include <iostream>
using namespace m3shapes;
void path(const std::vector<Cubic>& cs) {
    std::cout<<"["; bool first=true;
    for(const auto &c:cs){
        if(!first) std::cout<<",";
        first=false;
        std::cout<<"["<<c.anchor0X()<<","<<c.anchor0Y()<<","<<c.control0X()<<","<<c.control0Y()
                 <<","<<c.control1X()<<","<<c.control1Y()<<","<<c.anchor1X()<<","<<c.anchor1Y()<<"]";
    }
    std::cout<<"]";
}
int main(){
    using M=MaterialShapes;
    using S=M::ShapeType;
    const char *names[]={"Circle","Cookie9Sided","SoftBurst","Cookie12Sided","Cookie4Sided","Cookie6Sided","Cookie7Sided","Oval","Pill","Clover4Leaf","Clover8Leaf","Flower","Pentagon"};
    S types[]={S::Circle,S::Cookie9Sided,S::SoftBurst,S::Cookie12Sided,S::Cookie4Sided,S::Cookie6Sided,S::Cookie7Sided,S::Oval,S::Pill,S::Clover4Leaf,S::Clover8Leaf,S::Flower,S::Pentagon};
    std::cout<<"{\"shapes\":{";
    static_assert(std::size(types)==std::size(names));
    for(size_t i=0;i<std::size(types);i++){
        if(i)std::cout<<",";
        std::cout<<"\""<<names[i]<<"\":";
        path(M::getShape(types[i]).cubics());
    }
    std::cout<<"},\"morphs\":[";
    for(int i=0;i<4;i++){
        Morph m(M::getShape(types[i]),M::getShape(types[(i+1)%4]));
        if(i)std::cout<<",";
        std::cout<<"[";path(m.asCubics(0));std::cout<<",";path(m.asCubics(1));std::cout<<"]";
    }
    std::cout<<"]}\n";
}
